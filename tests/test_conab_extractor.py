"""
Basic tests for Brazil CONAB Progress Data Extractor
"""
import unittest
import sys
import os
from pathlib import Path

# Add the parent directory to the path so we can import the module
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from br_conab_progress import BrazilConabProgressExtractor


class TestBrazilConabProgressExtractor(unittest.TestCase):
    """Test cases for the Brazil CONAB Progress Data Extractor"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.extractor = BrazilConabProgressExtractor()
    
    def test_extractor_initialization(self):
        """Test that the extractor initializes correctly"""
        self.assertIsInstance(self.extractor, BrazilConabProgressExtractor)
        self.assertEqual(self.extractor.filename, 'BR_CONAB_PROGRESS.csv')
    
    def test_state_mapping(self):
        """Test that state mapping contains expected states"""
        expected_states = ['SP', 'MT', 'RS', 'PR', 'GO', 'BA', 'MG', 'MS', 'SC', 'TO', 'MA', 'PI']
        for state in expected_states:
            self.assertIn(state, self.extractor.state_mapping.values())
    
    def test_crop_mapping(self):
        """Test that crop mapping contains expected crops"""
        expected_crops = ['Soy', 'Corn', 'Cotton', 'Rice', 'Beans']
        for crop in expected_crops:
            self.assertIn(crop, self.extractor.crop_mapping.values())
    
    def test_season_mapping(self):
        """Test that season mapping contains expected seasons"""
        expected_seasons = ['1st', '2nd', '3rd']
        for season in expected_seasons:
            self.assertIn(season, self.extractor.season_mapping.values())
    
    def test_available_years(self):
        """Test that available years are reasonable"""
        years = self.extractor.available_years
        self.assertIsInstance(years, list)
        # Should include recent years
        self.assertTrue(any(year >= 2022 for year in years))
    
    def test_date_extraction_from_filename(self):
        """Test date extraction from filename"""
        # Test 2025 filename format
        test_path = "temp/conab_progress/2025/plantio-e-colheita-30-12-a-05-01.xlsx"
        date = self.extractor._extract_date_from_filename(test_path)
        self.assertEqual(date, "2025-01-05")
        
        # Test older format
        test_path_old = "2022/26-12-2022/PlantioZeZcolheitaZ18-12ZaZ24-12.xlsx"
        date_old = self.extractor._extract_date_from_filename(test_path_old)
        self.assertEqual(date_old, "2022-12-26")


if __name__ == '__main__':
    unittest.main()

