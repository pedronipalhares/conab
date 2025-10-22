# Brazil CONAB Progress Data Extractor

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.7+](https://img.shields.io/badge/python-3.7+-blue.svg)](https://www.python.org/downloads/)
[![Code style: black](https://img.shields.io/badge/code%20style-black-000000.svg)](https://github.com/psf/black)

This project extracts planting and harvesting progress data from Brazil's National Supply Company (CONAB) reports. The data includes crop progress percentages by state, season, and date for various agricultural commodities.

## 🚀 Quick Start

```bash
# Clone the repository
git clone https://github.com/yourusername/brazil-conab-progress.git
cd brazil-conab-progress

# Install dependencies
pip install -r requirements.txt

# Run the extractor
python br_conab_progress.py
```

## Overview

The CONAB (Companhia Nacional de Abastecimento) is a Brazilian government agency that monitors agricultural production and provides regular reports on crop progress. This extractor processes both historical data (2022-2024) and current data (2025) to create comprehensive datasets of planting and harvesting progress.

**Current Data Coverage:**
- **5,123 total records** extracted from CONAB reports
- **3 crops**: Soy, Corn, Cotton
- **12 states**: Major Brazilian agricultural regions
- **4 years**: 2022-2025 data
- **2 data types**: Planting and harvesting progress

## Features

- **Multi-year data extraction**: Supports data from 2022 to 2025
- **Dual data types**: Extracts both planting and harvesting progress data
- **State-level granularity**: Data broken down by 12 major Brazilian agricultural states
- **Crop coverage**: Currently supports Soy, Corn, and Cotton (expandable to other crops)
- **Season tracking**: Handles multiple growing seasons (1st, 2nd, 3rd)
- **Automated downloading**: Automatically downloads and processes CONAB reports
- **Data validation**: Cleans and validates extracted data
- **Historical + Current**: Combines archived data (2022-2024) with live data (2025)

## Data Structure

The extracted data includes the following fields:

- **Date**: Report date (YYYY-MM-DD format)
- **Crop**: Standardized crop name (e.g., "Soy", "Corn", "Cotton")
- **Season**: Growing season (1st, 2nd, 3rd)
- **State**: Brazilian state code (e.g., "SP", "MT", "RS")
- **Percentage**: Progress percentage (0-100)

## Output Files

The extractor generates two CSV files:

- `BR_CONAB_PROGRESS_PLANTING.csv`: Planting progress data
- `BR_CONAB_PROGRESS_HARVESTING.csv`: Harvesting progress data

## Supported Crops

Based on the extracted data, the following crops are currently supported:

- **Soy** (Soybeans)
- **Corn** (Maize)
- **Cotton**

*Note: The extractor is designed to support additional crops (Rice, Beans, Wheat, etc.) as they become available in CONAB reports.*

## Supported States

Based on the extracted data, the following 12 Brazilian states are currently covered:

- **BA** (Bahia)
- **GO** (Goiás)
- **MA** (Maranhão)
- **MG** (Minas Gerais)
- **MS** (Mato Grosso do Sul)
- **MT** (Mato Grosso)
- **PI** (Piauí)
- **PR** (Paraná)
- **RS** (Rio Grande do Sul)
- **SC** (Santa Catarina)
- **SP** (São Paulo)
- **TO** (Tocantins)

*Note: These states represent the major agricultural regions in Brazil. The extractor can be extended to support additional states as they appear in CONAB reports.*

## Usage

### Basic Usage

```python
from br_conab_progress import BrazilConabProgressExtractor

# Create extractor instance
extractor = BrazilConabProgressExtractor()

# Extract data
df = extractor.extract()

# Save to CSV files
extractor.save(df)
```

### Command Line Usage

```bash
python br_conab_progress.py
```

## Requirements

- Python 3.7+
- pandas
- numpy
- requests
- beautifulsoup4
- openpyxl (for Excel file processing)

## 📦 Installation

```bash
git clone https://github.com/yourusername/brazil-conab-progress.git
cd brazil-conab-progress
pip install -r requirements.txt
```

## 🛠️ Development Setup

```bash
# Clone the repository
git clone https://github.com/yourusername/brazil-conab-progress.git
cd brazil-conab-progress

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Run the extractor
python br_conab_progress.py
```

## Data Sources

- **Historical data (2022-2024)**: Downloaded from CONAB's official archives
- **Current data (2025)**: Scraped from CONAB's progress reports website
- **Base URL**: https://www.gov.br/conab/pt-br/atuacao/informacoes-agropecuarias/safras/progresso-de-safra

## Technical Details

### Data Processing

1. **File Discovery**: Automatically finds and downloads CONAB progress reports
2. **Excel Processing**: Extracts data from Excel files with complex layouts
3. **Data Cleaning**: Standardizes crop names, state codes, and date formats
4. **Validation**: Removes invalid data and handles missing values
5. **Deduplication**: Removes duplicate records, keeping the most recent data
6. **State Mapping**: Maps 12 major Brazilian agricultural states
7. **Crop Standardization**: Normalizes crop names (Soy, Corn, Cotton)

### Error Handling

- Graceful handling of network timeouts and connection errors
- Robust parsing of malformed Excel files
- Comprehensive logging for debugging and monitoring
- Fallback mechanisms for missing or corrupted data

## File Structure

```
conab/
├── br_conab_progress.py          # Main extractor script
├── README.md                     # This file
├── .gitignore                    # Git ignore rules
├── temp/                         # Temporary files (auto-created)
│   └── conab_progress/           # Downloaded CONAB files
└── *.csv                         # Generated output files
```

## Notes

- The extractor creates a `temp/` directory for caching downloaded files
- CSV output files are saved in the same directory as the script
- The script handles SSL certificate issues automatically
- Large datasets may take several minutes to process
- Network connectivity is required for downloading current data

## License

This project is for educational and research purposes. Please respect CONAB's data usage policies and terms of service.

## 🤝 Contributing

We welcome contributions! Please see our [Contributing Guidelines](CONTRIBUTING.md) for details.

### How to Contribute

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add some amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## ⚠️ Disclaimer

This tool is not officially affiliated with CONAB. Data accuracy depends on the source reports and may contain errors. Always verify critical data with official sources.

## 🙏 Acknowledgments

- [CONAB (Companhia Nacional de Abastecimento)](https://www.gov.br/conab/) for providing the data
- The Brazilian agricultural community for their valuable feedback
- Open source contributors who helped improve this project
