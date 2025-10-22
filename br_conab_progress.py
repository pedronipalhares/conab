"""
Extractor for CONAB planting and harvesting progress data from Brazil
Extracts both planting and harvesting percentages by crop, state, and date from CONAB progress reports
"""
import pandas as pd
import numpy as np
import requests
import logging
from pathlib import Path
from datetime import datetime
import os
import zipfile
import io
from typing import Dict, List, Optional, Tuple
import urllib3
import re
import concurrent.futures
from urllib.parse import urljoin
from bs4 import BeautifulSoup
# Removed import_utils dependency - saving directly to current folder

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Disable SSL warnings
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

class BrazilConabProgressExtractor:
    """Extractor for CONAB planting and harvesting progress data"""
    
    def __init__(self):
        """Initialize the extractor"""
        self.filename = 'BR_CONAB_PROGRESS.csv'
        self.cache_dir = Path('extractors/cache')
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        
        # Historical data URLs
        self.data_urls = {
            2022: 'https://arquivosportal.conab.gov.br/api/public/dl/lvdzd4M6/progressodesafra/2022.zip',
            2023: 'https://arquivosportal.conab.gov.br/api/public/dl/oTQZ6N06/progressodesafra/2023.zip',
            2024: 'https://arquivosportal.conab.gov.br/api/public/dl/__RgwV3s/progressodesafra/2024.zip',
            2025: None  # 2025 data is available as individual files in temp directory
        }
        
        # Get available years from temp directory
        self.available_years = self._get_available_years()
        
        # State name mapping to standard codes
        self.state_mapping = {
            'Acre': 'AC', 'Alagoas': 'AL', 'Amapá': 'AP', 'Amazonas': 'AM',
            'Bahia': 'BA', 'Ceará': 'CE', 'Distrito Federal': 'DF', 'Espírito Santo': 'ES',
            'Goiás': 'GO', 'Maranhão': 'MA', 'Mato Grosso': 'MT', 'Mato Grosso do Sul': 'MS',
            'Minas Gerais': 'MG', 'Pará': 'PA', 'Paraíba': 'PB', 'Paraná': 'PR',
            'Pernambuco': 'PE', 'Piauí': 'PI', 'Rio de Janeiro': 'RJ', 'Rio Grande do Norte': 'RN',
            'Rio Grande do Sul': 'RS', 'Rondônia': 'RO', 'Roraima': 'RR', 'Santa Catarina': 'SC',
            'São Paulo': 'SP', 'Sergipe': 'SE', 'Tocantins': 'TO'
        }
        
        # Crop name mapping to standardized names
        self.crop_mapping = {
            'SOJA': 'Soy',
            'MILHO': 'Corn', 
            'TRIGO': 'Wheat',
            'ARROZ': 'Rice',
            'FEIJÃO': 'Beans',
            'ALGODÃO': 'Cotton',
            'GIRASSOL': 'Sunflower',
            'SORGO': 'Sorghum',
            'AMENDOIM': 'Peanut',
            'AVEIA': 'Oats',
            'CENTEIO': 'Rye',
            'CEVADA': 'Barley',
            'CANOLA': 'Canola',
            'TRITICALE': 'Triticale'
        }
        
        # Season mapping
        self.season_mapping = {
            '1ª': '1st',
            '2ª': '2nd', 
            '3ª': '3rd',
            'PRIMEIRA': '1st',
            'SEGUNDA': '2nd',
            'TERCEIRA': '3rd',
            'SAFRINHA': '2nd'
        }
        
        # Dynamic season year mapping - will be populated based on data found
        self.season_year_mapping = {}
        
    def _download_zip_file(self, year: int) -> bytes:
        """Download the zip file for a given year"""
        url = self.data_urls[year]
        logger.info(f"Downloading data for {year} from {url}")
        
        response = requests.get(url, verify=False)
        response.raise_for_status()
        
        return response.content
    
    def _extract_progress_data_from_file(self, file_path: str, year: int) -> List[Dict]:
        """Extract both planting and harvesting data from a single Excel file"""
        try:
            df = pd.read_excel(file_path, header=None)
            progress_data = []
            
            # Find all planting sections (Semeadura)
            planting_sections = []
            for i in range(len(df)):
                row = df.iloc[i].tolist()
                if any('Semeadura' in str(cell) for cell in row if pd.notna(cell)):
                    planting_sections.append(i)
            
            # Find all harvesting sections (Colheita)
            harvesting_sections = []
            for i in range(len(df)):
                row = df.iloc[i].tolist()
                if any('Colheita' in str(cell) for cell in row if pd.notna(cell)):
                    harvesting_sections.append(i)
            
            # Track processed crop/season combinations to avoid duplicates
            processed_combinations = set()
            
            # Process planting sections
            for section_start in planting_sections:
                crop_name, season = self._extract_crop_and_season(df, section_start)
                if not crop_name:
                    continue
                
                combination_key = f"planting_{crop_name}_{season}"
                if combination_key in processed_combinations:
                    continue
                processed_combinations.add(combination_key)
                
                # Extract planting data
                planting_data = self._extract_section_data(df, section_start, 'planting', crop_name, season, file_path)
                progress_data.extend(planting_data)
            
            # Process harvesting sections
            for section_start in harvesting_sections:
                crop_name, season = self._extract_crop_and_season(df, section_start)
                if not crop_name:
                    continue
                
                combination_key = f"harvesting_{crop_name}_{season}"
                if combination_key in processed_combinations:
                    continue
                processed_combinations.add(combination_key)
                
                # Extract harvesting data
                harvesting_data = self._extract_section_data(df, section_start, 'harvesting', crop_name, season, file_path)
                progress_data.extend(harvesting_data)
            
            return progress_data
            
        except Exception as e:
            logger.warning(f"Error processing file {file_path}: {str(e)}")
            return []
    
    def _extract_crop_and_season(self, df: pd.DataFrame, section_start: int) -> Tuple[Optional[str], Optional[str]]:
        """Extract crop name and season from the section"""
        crop_name = None
        season = None
        
        # Look for crop name and season in the rows before and after the section
        # Check a broader range to catch crop names that might be in different positions
        search_range = range(max(0, section_start - 50), min(section_start + 10, len(df)))
        
        # Look for crop names in a more focused range around the section
        # Only look for crops that are explicitly mentioned in the immediate context
        found_crops = []
        
        # Use a very focused search range - only look at rows immediately before the section
        # This prevents finding crop references from other sections
        focused_range = range(max(0, section_start - 3), min(section_start + 1, len(df)))
        
        for i in focused_range:
            row = df.iloc[i].tolist()
            row_str = ' '.join([str(cell) for cell in row if pd.notna(cell)])
            
            # Look for crop names - only include corn, soy, and cotton
            # But be more specific about the context
            for crop_key in self.crop_mapping.keys():
                if crop_key in row_str.upper():
                    # More specific matching to avoid false positives
                    if (crop_key == 'MILHO' and ('MILHO' in row_str.upper() and ('Safra' in row_str or '1ª' in row_str))) or \
                       (crop_key == 'SOJA' and ('SOJA' in row_str.upper() and ('Safra' in row_str or '1ª' in row_str))) or \
                       (crop_key == 'ALGODÃO' and ('ALGODÃO' in row_str.upper() and ('Safra' in row_str or '1ª' in row_str))):
                        
                        # Look for season indicators in the same row
                        season = None
                        for season_key in self.season_mapping.keys():
                            if season_key in row_str.upper():
                                season = self.season_mapping[season_key]
                                break
                        
                        # Look for year-based season indicators using regex
                        if season is None:
                            import re
                            # Look for patterns like "2024/25", "2025/26", etc.
                            year_pattern = re.search(r'(\d{4})/(\d{2,4})', row_str)
                            if year_pattern:
                                season = '1st'  # Most harvest seasons are 1st season
                                # Cache this pattern for future use
                                season_key = year_pattern.group(0)
                                if season_key not in self.season_year_mapping:
                                    self.season_year_mapping[season_key] = '1st'
                            else:
                                # Also look for single year patterns like "2025"
                                single_year_pattern = re.search(r'\b(20\d{2})\b', row_str)
                                if single_year_pattern:
                                    season = '1st'
                        
                        # If no season found, default to 1st season
                        if season is None:
                            season = '1st'
                            
                        # Store the found crop with its distance from section_start
                        # Only add if this crop is actually in the immediate context of the section
                        if abs(i - section_start) <= 5:  # Only consider crops very close to the section
                            found_crops.append({
                                'crop': self.crop_mapping[crop_key],
                                'season': season,
                                'distance': abs(i - section_start),
                                'row': i,
                                'context': row_str
                            })
                        break
        
        # If we found crops, use the closest one to the section
        if found_crops:
            # Sort by distance (closest first)
            found_crops.sort(key=lambda x: x['distance'])
            crop_name = found_crops[0]['crop']
            season = found_crops[0]['season']
            logger.debug(f"Found crop {crop_name} at row {found_crops[0]['row']} (distance: {found_crops[0]['distance']}) - Context: {found_crops[0]['context']}")
        
        return crop_name, season
    
    def _extract_section_data(self, df: pd.DataFrame, section_start: int, data_type: str, 
                            crop_name: str, season: str, file_path: str) -> List[Dict]:
        """Extract data from a specific section (planting or harvesting)"""
        data = []
        
        # Find the data table after the section header
        data_start = None
        for i in range(section_start, min(section_start + 20, len(df))):
            row = df.iloc[i].tolist()
            # Look for various table headers
            if any(header in str(cell) for cell in row if pd.notna(cell) 
                   for header in ['Unidade da Federação', 'Estado Semana até', 'Estado']):
                data_start = i + 1
                break
        
        if not data_start:
            return data
        
        # Extract the date from the file name
        file_date = self._extract_date_from_filename(file_path)
        
        # Extract state data - but limit to a reasonable range to avoid cross-contamination
        # Stop when we hit the next crop section or another major section
        max_rows = min(data_start + 30, len(df))  # Limit to 30 rows to avoid cross-contamination
        
        for i in range(data_start, max_rows):
            row = df.iloc[i].tolist()
            if len(row) >= 2 and pd.notna(row[1]) and str(row[1]).strip():
                state_name = str(row[1]).strip()
                
                # Stop if we hit another crop section header or summary row
                if (any(crop in state_name.upper() for crop in ['MILHO', 'SOJA', 'ALGODÃO', 'ARROZ', 'FEIJÃO']) or
                    state_name in ['7 estados', '8 estados', '9 estados', '12 estados', '6 estados', 'Total', 'Média']):
                    break
                
                # Skip if it's not a state name
                if (state_name.isdigit() or any(year in state_name for year in ['2022', '2023', '2024', '2025'])):
                    continue
                
                # Get state code
                state_code = self.state_mapping.get(state_name, state_name)
                
                # Skip if we couldn't map the state
                if state_code == state_name and state_code not in ['BA', 'GO', 'MA', 'MG', 'MS', 'MT', 'PI', 'PR', 'RS', 'SC', 'SP', 'TO']:
                    continue
                
                # Extract percentage - take the current period column
                # For newer files with 6 columns, the current period is usually the second-to-last column
                # (last column is often 5-year average)
                percentage = None
                
                # Try to find the current period column (usually second-to-last or third-to-last)
                if len(row) >= 6:
                    # For 6-column format: [nan, state, 2024, 2025, current_week, 5_year_avg]
                    # We want column index 4 (current_week)
                    candidate_columns = [4, 3, 2]  # Try current week, then 2025, then 2024
                else:
                    # For older formats, fall back to last column logic
                    candidate_columns = list(range(len(row) - 1, 0, -1))
                
                for j in candidate_columns:
                    if j < len(row) and pd.notna(row[j]) and str(row[j]).strip() not in ['-', '']:
                        try:
                            percentage = float(str(row[j]).replace('%', '').replace(',', '.'))
                            break
                        except (ValueError, TypeError):
                            continue
                
                if percentage is not None and percentage >= 0:
                    data.append({
                        'Date': file_date,
                        'Crop': crop_name,
                        'Season': season,
                        'State': state_code,
                        'Type': data_type,
                        'Percentage': percentage
                    })
        
        return data
    
    def _extract_date_from_filename(self, file_path: str) -> str:
        """Extract date from filename"""
        try:
            # For 2025 files, extract date from filename like "plantio-e-colheita-30-12-a-05-01.xlsx"
            if 'plantio-e-colheita' in file_path:
                filename = file_path.split('/')[-1]
                # Extract date range from filename like "plantio-e-colheita-30-12-a-05-01.xlsx"
                import re
                match = re.search(r'(\d{2})-(\d{2})-a-(\d{2})-(\d{2})', filename)
                if match:
                    start_day, start_month, end_day, end_month = match.groups()
                    # Use the end date as the reference date
                    year = 2025  # All 2025 files
                    return f"{year}-{end_month.zfill(2)}-{end_day.zfill(2)}"
            
            # For older files, extract date from path like "2022/26-12-2022/PlantioZeZcolheitaZ18-12ZaZ24-12.xlsx"
            parts = file_path.split('/')
            if len(parts) >= 2:
                date_part = parts[-2]  # e.g., "26-12-2022"
                # Convert to YYYY-MM-DD format
                day, month, year = date_part.split('-')
                return f"{year}-{month.zfill(2)}-{day.zfill(2)}"
        except:
            pass
        
        # Fallback to current date
        return datetime.now().strftime('%Y-%m-%d')
    
    def _download_2025_files(self) -> None:
        """Download all 2025 CONAB progress files"""
        logger.info("Downloading 2025 CONAB progress files...")
        
        # Create output directory
        output_dir = Path("temp/conab_progress/2025")
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # Check if files already exist
        existing_files = list(output_dir.glob("plantio-e-colheita*.xlsx"))
        if len(existing_files) >= 40:  # If we have a good number of files, skip download
            logger.info(f"Found {len(existing_files)} existing 2025 files, skipping download")
            return
        
        base_url = "https://www.gov.br/conab/pt-br/atuacao/informacoes-agropecuarias/safras/progresso-de-safra"
        
        def get_page_files(page_num):
            """Get files from a single page"""
            url = f"{base_url}?b_start:int={page_num * 20}"
            
            try:
                response = requests.get(url, timeout=10)
                response.raise_for_status()
                
                soup = BeautifulSoup(response.text, 'html.parser')
                
                # Find ALL "Acompanhamento das Lavouras" titles
                titles = soup.find_all('a', href=True, string=re.compile(r'Acompanhamento das Lavouras'))
                
                page_files = []
                
                # Look for ALL links containing both 'plantio' and 'colheita' (broader pattern)
                all_page_links = soup.find_all('a', href=True)
                for link in all_page_links:
                    href = link.get('href', '')
                    text = link.get_text(strip=True)
                    
                    # Look for files containing both 'plantio' and 'colheita' (case insensitive)
                    if (('plantio' in href.lower() and 'colheita' in href.lower()) or 
                        ('plantio' in text.lower() and 'colheita' in text.lower())) and 'fenologia' not in href.lower():
                        
                        full_url = urljoin(base_url, href)
                        page_files.append(full_url)
                        logger.info(f"Found plantio+colheita file: {full_url}")
                        
                        # Also try with .xlsx extension if not already present
                        if not href.endswith('.xlsx'):
                            href_with_xlsx = href + '.xlsx'
                            full_url_xlsx = urljoin(base_url, href_with_xlsx)
                            page_files.append(full_url_xlsx)
                
                return page_files
                
            except Exception as e:
                logger.error(f"Error on page {page_num + 1}: {e}")
                return []
        
        def download_file_fast(url, output_dir):
            """Download a single file"""
            try:
                response = requests.get(url, timeout=5)
                response.raise_for_status()
                
                # Extract filename from URL
                filename = url.split('/')[-1]
                if not filename.endswith('.xlsx'):
                    filename += '.xlsx'
                filepath = output_dir / filename
                
                with open(filepath, 'wb') as f:
                    f.write(response.content)
                
                return True, filename
                
            except Exception as e:
                # If the first attempt failed, try without .xlsx extension
                if url.endswith('.xlsx'):
                    try:
                        url_without_xlsx = url[:-5]  # Remove .xlsx
                        response = requests.get(url_without_xlsx, timeout=5)
                        response.raise_for_status()
                        
                        filename = url_without_xlsx.split('/')[-1] + '.xlsx'
                        filepath = output_dir / filename
                        
                        with open(filepath, 'wb') as f:
                            f.write(response.content)
                        
                        return True, filename
                    except:
                        pass
                
                return False, str(e)
        
        # Use thread pool to check MANY pages in parallel
        all_files = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=30) as executor:
            # Submit requests for MANY pages to find all files
            futures = [executor.submit(get_page_files, page) for page in range(0, 100)]  # Check 100 pages
            
            for future in concurrent.futures.as_completed(futures):
                try:
                    page_files = future.result()
                    all_files.extend(page_files)
                    if page_files:
                        logger.info(f"Found {len(page_files)} files on a page")
                except Exception as e:
                    logger.error(f"Error processing page: {e}")
        
        # Remove duplicates and sort
        all_files = sorted(list(set(all_files)))
        logger.info(f"Found {len(all_files)} unique files to download")
        
        # Download all files in parallel
        success_count = 0
        with concurrent.futures.ThreadPoolExecutor(max_workers=15) as executor:
            # Submit all download requests at once
            download_futures = {executor.submit(download_file_fast, url, output_dir): url for url in all_files}
            
            for future in concurrent.futures.as_completed(download_futures):
                url = download_futures[future]
                try:
                    success, result = future.result()
                    if success:
                        success_count += 1
                        logger.info(f"Downloaded: {result}")
                    else:
                        logger.error(f"Failed to download {url}: {result}")
                except Exception as e:
                    logger.error(f"Error downloading {url}: {e}")
        
        logger.info(f"Downloaded {success_count}/{len(all_files)} files successfully")

    def _get_available_years(self) -> List[int]:
        """Get available years from temp directory"""
        temp_dir = Path("temp/conab_progress")
        if temp_dir.exists():
            years = []
            for year_dir in temp_dir.iterdir():
                if year_dir.is_dir() and year_dir.name.isdigit():
                    # Check if there are any files in this year
                    files = list(year_dir.glob("**/PlantioZeZcolheita*.xlsx")) + list(year_dir.glob("**/PlantioZeZColheita*.xlsx"))
                    # For 2025, also check for individual files
                    if year_dir.name == "2025":
                        files.extend(list(year_dir.glob("**/plantio-e-colheita*.xlsx")))
                    if files:
                        years.append(int(year_dir.name))
            return sorted(years)
        else:
            # Fallback to default years
            return [2022, 2023, 2024, 2025]
    
    def _process_year_data(self, year: int) -> List[Dict]:
        """Process all data for a given year"""
        logger.info(f"Processing data for year {year}")
        
        # For 2025, download files if needed
        if year == 2025:
            self._download_2025_files()
        
        # Check if files already exist in temp directory
        temp_dir = Path(f"temp/conab_progress/{year}")
        if temp_dir.exists():
            logger.info(f"Using existing files from {temp_dir}")
            all_progress_data = []
            
            # Find all files in the temp directory
            files = list(temp_dir.glob("**/PlantioZeZcolheita*.xlsx")) + list(temp_dir.glob("**/PlantioZeZColheita*.xlsx"))
            
            # For 2025, also include individual files
            if year == 2025:
                files.extend(list(temp_dir.glob("**/plantio-e-colheita*.xlsx")))
            
            logger.info(f"Found {len(files)} files for {year}")
            
            for file_path in files:
                try:
                    # Process the file
                    progress_data = self._extract_progress_data_from_file(str(file_path), year)
                    all_progress_data.extend(progress_data)
                    
                except Exception as e:
                    logger.warning(f"Error processing file {file_path}: {str(e)}")
                    continue
        else:
            # Download zip file if temp directory doesn't exist
            logger.info(f"Temp directory not found, downloading data for {year}")
            zip_content = self._download_zip_file(year)
            
            # Extract zip file
            with zipfile.ZipFile(io.BytesIO(zip_content)) as zip_file:
                all_progress_data = []
                
                # Find all files
                files = [f for f in zip_file.namelist() if ('PlantioZeZcolheita' in f or 'PlantioZeZColheita' in f) and f.endswith('.xlsx')]
                
                logger.info(f"Found {len(files)} files for {year}")
                
                for file_name in files:
                    try:
                        # Extract file content
                        with zip_file.open(file_name) as file_content:
                            # Save to temporary file
                            temp_path = f"temp/conab_progress/{year}/{file_name}"
                            os.makedirs(os.path.dirname(temp_path), exist_ok=True)
                            
                            with open(temp_path, 'wb') as temp_file:
                                temp_file.write(file_content.read())
                            
                            # Process the file
                            progress_data = self._extract_progress_data_from_file(temp_path, year)
                            all_progress_data.extend(progress_data)
                            
                            # Clean up temp file
                            os.remove(temp_path)
                            
                    except Exception as e:
                        logger.warning(f"Error processing file {file_name}: {str(e)}")
                        continue
        
        logger.info(f"Extracted {len(all_progress_data)} progress records for {year}")
        return all_progress_data
    
    def extract(self) -> pd.DataFrame:
        """
        Extract planting and harvesting progress data from CONAB
        
        Returns:
            DataFrame with progress data
        """
        all_data = []
        
        for year in self.available_years:
            try:
                year_data = self._process_year_data(year)
                all_data.extend(year_data)
            except Exception as e:
                logger.error(f"Error processing year {year}: {str(e)}")
                continue
        
        if not all_data:
            raise ValueError("No progress data was extracted")
        
        # Convert to DataFrame
        df = pd.DataFrame(all_data)
        
        # Clean and validate data
        df = df.dropna(subset=['Date', 'Crop', 'State', 'Percentage'])
        df = df[df['Percentage'] >= 0]
        df = df[df['Percentage'] <= 100]
        
        # Convert date to datetime
        df['Date'] = pd.to_datetime(df['Date'])
        
        # Remove duplicates by keeping the latest percentage for each combination
        df = df.sort_values(['Date', 'Crop', 'Season', 'State', 'Type', 'Percentage']).drop_duplicates(subset=['Date', 'Crop', 'Season', 'State', 'Type'], keep='last')
        
        # Sort by date, crop, state
        df = df.sort_values(['Date', 'Crop', 'State', 'Type']).reset_index(drop=True)
        
        # Select final columns
        df = df[['Date', 'Crop', 'Season', 'State', 'Type', 'Percentage']]
        
        logger.info(f"Successfully extracted {len(df)} progress records")
        logger.info(f"Date range: {df['Date'].min()} to {df['Date'].max()}")
        logger.info(f"Crops: {sorted(df['Crop'].unique())}")
        logger.info(f"States: {sorted(df['State'].unique())}")
        logger.info(f"Types: {sorted(df['Type'].unique())}")
        
        return df
    
    def save(self, df: pd.DataFrame) -> None:
        """
        Save extracted data to separate CSV files for planting and harvesting
        
        Args:
            df: DataFrame to save
        """
        try:
            # Split data by Type
            planting_df = df[df['Type'] == 'planting'].copy()
            harvesting_df = df[df['Type'] == 'harvesting'].copy()
            
            # Remove Type column as it's no longer needed
            planting_df = planting_df.drop('Type', axis=1)
            harvesting_df = harvesting_df.drop('Type', axis=1)
            
            # Create separate filenames in current directory
            planting_filename = self.filename.replace('.csv', '_PLANTING.csv')
            harvesting_filename = self.filename.replace('.csv', '_HARVESTING.csv')
            
            # Save planting data
            if not planting_df.empty:
                planting_df.to_csv(planting_filename, index=False)
                logger.info(f"Saved {len(planting_df)} planting records to {planting_filename}")
            else:
                logger.warning("No planting data to save")
            
            # Save harvesting data
            if not harvesting_df.empty:
                harvesting_df.to_csv(harvesting_filename, index=False)
                logger.info(f"Saved {len(harvesting_df)} harvesting records to {harvesting_filename}")
            else:
                logger.warning("No harvesting data to save")
            
            logger.info(f"Total records processed: {len(df)} (Planting: {len(planting_df)}, Harvesting: {len(harvesting_df)})")
            
        except Exception as e:
            raise ValueError(f"Failed to save data: {str(e)}")

def run():
    """Entry point for the extractor"""
    try:
        extractor = BrazilConabProgressExtractor()
        df = extractor.extract()
        extractor.save(df)
        return df
    except Exception as e:
        logger.error(f"Error running Brazil CONAB progress extractor: {str(e)}")
        raise

if __name__ == '__main__':
    run()
