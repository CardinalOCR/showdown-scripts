# pip install pytesseract pillow requests python-dotenv
import os
import requests
import time
from dotenv import load_dotenv
import statistics
# Tesseract imports
import pytesseract
from PIL import Image

# Load environment variables
load_dotenv()

# API Configuration
CARDINAL_API_KEY = ""

# Test files - These should be local image/PDF files
TEST_FILES = ["handwriting.png", "tables.png", "annotations.png"]

def check_dependencies():
    """Check if Tesseract and other dependencies are available"""
    try:
        # Test Tesseract installation
        version = pytesseract.get_tesseract_version()
        print(f"✅ Tesseract version: {version}")
        
        # Check Cardinal API key
        if not CARDINAL_API_KEY:
            print("❌ Cardinal API key not found")
            return False
        print("✅ Cardinal API key loaded")
        
        return True
    except Exception as e:
        print(f"❌ Tesseract not found or not properly installed: {e}")
        print("💡 Install Tesseract: https://github.com/tesseract-ocr/tesseract")
        return False

def tesseract_extraction(file_path):
    """Extract text using Tesseract OCR"""
    try:
        print(f"  🔸 Running Tesseract OCR extraction...")
        
        # Open image
        image = Image.open(file_path)
        
        # Configure Tesseract for better results
        custom_config = r'--oem 3 --psm 6'  # OEM 3 = Default, PSM 6 = Single uniform block
        
        # Extract text
        extracted_text = pytesseract.image_to_string(image, config=custom_config)
        
        if extracted_text.strip():
            print(f"    ✅ Successfully extracted {len(extracted_text)} characters")
            return extracted_text.strip()
        else:
            print(f"    ⚠️  No text found in image")
            return None
            
    except Exception as e:
        print(f"    ❌ Tesseract extraction failed: {e}")
        return None

def tesseract_extraction_advanced(file_path):
    """Extract text using Tesseract with advanced configuration"""
    try:
        print(f"  🔸 Running Tesseract OCR (Advanced) extraction...")
        
        # Open image
        image = Image.open(file_path)
        
        # Try different PSM modes for better results
        psm_modes = [6, 3, 4, 8]  # Different page segmentation modes
        best_result = ""
        best_confidence = 0
        
        for psm in psm_modes:
            try:
                custom_config = f'--oem 3 --psm {psm}'
                
                # Get text and confidence
                data = pytesseract.image_to_data(image, config=custom_config, output_type=pytesseract.Output.DICT)
                text = pytesseract.image_to_string(image, config=custom_config)
                
                # Calculate average confidence
                confidences = [int(conf) for conf in data['conf'] if int(conf) > 0]
                avg_confidence = sum(confidences) / len(confidences) if confidences else 0
                
                if avg_confidence > best_confidence and text.strip():
                    best_confidence = avg_confidence
                    best_result = text.strip()
                    
            except Exception:
                continue
        
        if best_result:
            print(f"    ✅ Best result with confidence: {best_confidence:.1f}%")
            return best_result
        else:
            print(f"    ⚠️  No text found with any PSM mode")
            return None
            
    except Exception as e:
        print(f"    ❌ Advanced Tesseract extraction failed: {e}")
        return None

def compare_with_cardinal(file_path, tesseract_text, tesseract_variant="Standard"):
    """Send Tesseract results to Cardinal for comparison"""
    try:
        print(f"  📊 Comparing Tesseract {tesseract_variant} with Cardinal...")
        
        compare_url = "https://api.trycardinal.ai/compare"
        headers = {"x-api-key": CARDINAL_API_KEY}
        
        with open(file_path, "rb") as f:
            files = {"file": f}
            data = {
                "originalResults": tesseract_text
            }
            response = requests.post(compare_url, headers=headers, files=files, data=data)
            response.raise_for_status()
            result = response.json()
        
        dashboard_url = result.get("dashboard_url")
        print(f"    ✅ Tesseract {tesseract_variant} vs Cardinal: {dashboard_url}")
        return dashboard_url
        
    except Exception as e:
        print(f"    ❌ Cardinal comparison failed: {e}")
        return None

def get_cardinal_extraction(file_path):
    """Get Cardinal's own extraction for direct comparison"""
    try:
        print(f"  🔸 Getting Cardinal OCR extraction...")
        
        extract_url = "https://api.trycardinal.ai/extract"
        headers = {"x-api-key": CARDINAL_API_KEY}
        
        with open(file_path, "rb") as f:
            files = {"file": f}
            response = requests.post(extract_url, headers=headers, files=files)
            response.raise_for_status()
            result = response.json()
        
        cardinal_text = result.get("extracted_text", "").strip()
        if cardinal_text:
            print(f"    ✅ Cardinal extracted {len(cardinal_text)} characters")
            return cardinal_text
        else:
            print(f"    ⚠️  Cardinal returned no text")
            return None
            
    except Exception as e:
        print(f"    ❌ Cardinal extraction failed: {e}")
        return None


def main():
    print("🚀 Tesseract vs Cardinal OCR Comparison")
    print("=" * 60)
    
    if not check_dependencies():
        return
    
    # Check if test files exist
    missing_files = [f for f in TEST_FILES if not os.path.exists(f)]
    if missing_files:
        print(f"❌ Missing files: {', '.join(missing_files)}")
        print(f"💡 Create test files or update TEST_FILES list in the script")
        return
    
    print(f"✅ Found all test files: {', '.join(TEST_FILES)}")
    print()
    
    all_results = {}
    similarities = []
    
    for file_path in TEST_FILES:
        print(f"📄 Processing: {file_path}")
        print("-" * 40)
        
        file_results = {
            'tesseract_standard': {'text': None, 'dashboard_url': None},
            'tesseract_advanced': {'text': None, 'dashboard_url': None},
            'cardinal': {'text': None},
            'similarities': {}
        }
        
        # Extract with standard Tesseract
        tesseract_text = tesseract_extraction(file_path)
        if tesseract_text:
            file_results['tesseract_standard']['text'] = tesseract_text
            dashboard_url = compare_with_cardinal(file_path, tesseract_text, "Standard")
            file_results['tesseract_standard']['dashboard_url'] = dashboard_url
        
        # Small delay between requests
        time.sleep(1)
        
        # Extract with advanced Tesseract
        tesseract_advanced_text = tesseract_extraction_advanced(file_path)
        if tesseract_advanced_text:
            file_results['tesseract_advanced']['text'] = tesseract_advanced_text
            dashboard_url = compare_with_cardinal(file_path, tesseract_advanced_text, "Advanced")
            file_results['tesseract_advanced']['dashboard_url'] = dashboard_url
        
        # Small delay between requests
        time.sleep(1)
        
        # Get Cardinal's own extraction for direct comparison
        cardinal_text = get_cardinal_extraction(file_path)
        all_results[file_path] = file_results
        print()
    
    # Summary
    print("📋 COMPARISON SUMMARY")
    print("=" * 60)
    
    for file_path, results in all_results.items():
        print(f"\n📄 {file_path}:")
        
        # Dashboard URLs
        if results['tesseract_standard']['dashboard_url']:
            print(f"  🔗 Tesseract Standard: {results['tesseract_standard']['dashboard_url']}")
        else:
            print(f"  ❌ Tesseract Standard: Failed")
            
        if results['tesseract_advanced']['dashboard_url']:
            print(f"  🔗 Tesseract Advanced: {results['tesseract_advanced']['dashboard_url']}")
        else:
            print(f"  ❌ Tesseract Advanced: Failed")
        
        # Similarities
        for comparison, similarity in results['similarities'].items():
            print(f"  📊 {comparison.replace('_', ' ').title()}: {similarity:.1f}%")
    
    # Overall statistics
    if similarities:
        print(f"\n📊 OVERALL SIMILARITY STATISTICS:")
        print("-" * 40)
        print(f"  Average Similarity: {statistics.mean(similarities):.1f}%")
        print(f"  Median Similarity: {statistics.median(similarities):.1f}%")
        print(f"  Min Similarity: {min(similarities):.1f}%")
        print(f"  Max Similarity: {max(similarities):.1f}%")
    
    # Success rate summary
    print(f"\n📊 SUCCESS RATES:")
    print("-" * 30)
    
    total_tests = len(TEST_FILES)
    standard_successes = sum(1 for results in all_results.values() 
                           if results['tesseract_standard']['dashboard_url'])
    advanced_successes = sum(1 for results in all_results.values() 
                           if results['tesseract_advanced']['dashboard_url'])
    cardinal_successes = sum(1 for results in all_results.values() 
                           if results['cardinal']['text'])
    
    print(f"  Tesseract Standard: {standard_successes}/{total_tests} ({(standard_successes/total_tests)*100:.1f}%)")
    print(f"  Tesseract Advanced: {advanced_successes}/{total_tests} ({(advanced_successes/total_tests)*100:.1f}%)")
    print(f"  Cardinal OCR: {cardinal_successes}/{total_tests} ({(cardinal_successes/total_tests)*100:.1f}%)")

if __name__ == "__main__":
    main()