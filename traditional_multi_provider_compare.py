# pip install azure-ai-documentintelligence azure-core mistralai boto3 textractor requests python-dotenv
import os, requests, tempfile
from dotenv import load_dotenv
import time

# Azure imports
from azure.ai.documentintelligence import DocumentIntelligenceClient
from azure.core.credentials import AzureKeyCredential
try:
    from azure.ai.documentintelligence.models import AnalyzeDocumentRequest, ContentFormat
except ImportError:
    try:
        from azure.ai.documentintelligence.models import AnalyzeDocumentRequest
        class ContentFormat:
            MARKDOWN = "markdown"
    except ImportError:
        AnalyzeDocumentRequest = None
        class ContentFormat:
            MARKDOWN = "markdown"

# Mistral imports
from mistralai import Mistral

# AWS Textract imports
import boto3
from textractor import Textractor
from textractor.data.constants import TextractFeatures
from textractor.data.text_linearization_config import TextLinearizationConfig
from botocore.exceptions import ClientError, NoCredentialsError

# Load environment variables
load_dotenv()

# API Keys and Configuration
CARDINAL_API_KEY = ""

# Azure Configuration
AZURE_ENDPOINT = ''
AZURE_KEY = ''

# Mistral Configuration
MISTRAL_API_KEY = ""

# AWS Configuration
AWS_REGION = "us-east-2"
AWS_PROFILE = "default"  # Change this to your AWS profile

# Test files - These should be local image/PDF files
TEST_FILES = ["handwriting.png", "tables.png", "annotations.png"]

# Test URLs for Mistral OCR (since it requires URLs, not local files)
# Replace these with your actual document URLs
TEST_URLS = []

# Services to test
SERVICES_TO_TEST = [
    {
        "name": "Azure Document Intelligence",
        "function": "azure_extraction"
    },
    {
        "name": "Mistral OCR",
        "function": "mistral_extraction"
    },
    {
        "name": "AWS Textract",
        "function": "textract_extraction"
    }
]

def check_api_keys():
    """Verify essential API keys are present"""
    keys = {
        "CARDINAL_API_KEY": CARDINAL_API_KEY,
        "AZURE_KEY": AZURE_KEY,
        "MISTRAL_API_KEY": MISTRAL_API_KEY,
    }
    
    missing = [k for k, v in keys.items() if not v]
    if missing:
        print(f"❌ Missing essential API keys: {', '.join(missing)}")
        return False
    
    print(f"✅ API keys loaded successfully")
    return True

def upload_file_to_temp_url(file_path):
    """Convert local file to a publicly accessible URL for services that need URLs"""
    # For this example, we'll assume you have a way to upload files to a temporary URL
    # You might need to implement this based on your infrastructure
    # For now, this is a placeholder that returns the local file path
    print(f"  📁 Using local file: {file_path}")
    return file_path

def azure_extraction(file_path):
    """Extract text using Azure Document Intelligence"""
    try:
        print(f"  🔸 Running Azure Document Intelligence extraction...")
        
        # Initialize client
        client = DocumentIntelligenceClient(
            endpoint=AZURE_ENDPOINT, 
            credential=AzureKeyCredential(AZURE_KEY)
        )
        
        # Read file content as bytes
        with open(file_path, "rb") as f:
            file_content = f.read()
        
        # Use the correct parameter name: bytes_source (not base64_source)
        # and pass the bytes directly, not in a dictionary
        if AnalyzeDocumentRequest:
            poller = client.begin_analyze_document(
                "prebuilt-layout",
                AnalyzeDocumentRequest(bytes_source=file_content),
                output_content_format=ContentFormat.MARKDOWN,
            )
        else:
            # Fallback for older versions
            poller = client.begin_analyze_document(
                "prebuilt-layout",
                AnalyzeDocumentRequest(bytes_source=file_content),
                output_content_format="markdown"
            )
        
        result = poller.result()
        
        if hasattr(result, 'content') and result.content:
            return result.content.strip()
        else:
            print(f"    ❌ No content found in Azure result")
            return None
            
    except Exception as e:
        print(f"    ❌ Azure Document Intelligence failed: {e}")
        return None

def mistral_extraction(file_path):
    """Extract text using Mistral OCR"""
    try:
        print(f"  🔸 Running Mistral OCR extraction...")
        
        # Initialize client
        client = Mistral(api_key=MISTRAL_API_KEY)
        
        # Check if file_path is already a URL or if we need to use TEST_URLS
        if file_path.startswith('http'):
            document_url = file_path
        else:
            # Map local files to their corresponding URLs
            file_to_url_map = {
                "handwriting.png": TEST_URLS[0],
                "tables.png": TEST_URLS[1], 
                "annotations.png": TEST_URLS[2]
            }
            
            filename = os.path.basename(file_path)
            if filename in file_to_url_map:
                document_url = file_to_url_map[filename]
                print(f"    📎 Using URL for {filename}")
            else:
                print(f"    ❌ No URL mapping found for {filename}")
                return None
        
        # Use the official Mistral OCR API
        ocr_response = client.ocr.process(
            model="mistral-ocr-latest",
            document={
                "type": "image_url",
                "image_url": document_url
            },
            include_image_base64=False  # Set to True if you want images included
        )
        
        # Extract text from all pages
        extracted_text = ""
        if hasattr(ocr_response, 'pages') and ocr_response.pages:
            for page in ocr_response.pages:
                if hasattr(page, 'markdown') and page.markdown:
                    extracted_text += page.markdown + "\n"
            
            if extracted_text.strip():
                print(f"    ✅ Successfully extracted text from {os.path.basename(file_path) if not file_path.startswith('http') else 'URL'}")
                return extracted_text.strip()
            else:
                print(f"    ⚠️  No text content found in OCR response")
                return None
        else:
            print(f"    ❌ No pages found in OCR response")
            return None
            
    except Exception as e:
        print(f"    ❌ Mistral OCR failed: {e}")
        return None

def textract_extraction(file_path):
    """Extract text using AWS Textract"""
    try:
        print(f"  🔸 Running AWS Textract extraction...")
        
        # Initialize Textractor
        try:
            textractor = Textractor(region_name=AWS_REGION, profile_name=AWS_PROFILE)
        except NoCredentialsError:
            print(f"    ❌ AWS credentials not found. Please configure your AWS credentials.")
            return None
        
        # Read file content
        with open(file_path, "rb") as f:
            file_content = f.read()
        
        # Use comprehensive features for best results
        features = [
            TextractFeatures.LAYOUT,
            TextractFeatures.TABLES,
        ]
        
        try:
            # Try with file path first
            document = textractor.analyze_document(
                file_source=file_path,
                features=features,
            )
        except Exception:
            try:
                # Fallback: try with bytes
                document = textractor.analyze_document(
                    file_source=file_content,
                    features=features,
                )
            except Exception:
                # Final fallback: simple text detection
                document = textractor.detect_document_text(
                    file_source=file_content
                )
        
        # Configure for markdown output
        config = TextLinearizationConfig(
            table_linearization_format="markdown"
        )
        
        return document.get_text(config).strip()
        
    except Exception as e:
        print(f"    ❌ AWS Textract failed: {e}")
        return None

def compare_with_cardinal(file_path, baseline_text, service_name):
    """Send to Cardinal for comparison"""
    try:
        print(f"  📊 Comparing {service_name} with Cardinal...")
        
        compare_url = "https://api.trycardinal.ai/markdown"
        headers = {"x-api-key": CARDINAL_API_KEY}
        
        with open(file_path, "rb") as f:
            files = {"file": f}
            data = {
                "originalResults": baseline_text
            }
            response = requests.post(compare_url, headers=headers, files=files, data=data)
            response.raise_for_status()
            result = response.json()
        
        dashboard_url = result.get("dashboard_url")
        print(f"    ✅ {service_name} vs Cardinal: {dashboard_url}")
        return dashboard_url
    except Exception as e:
        print(f"    ❌ Cardinal comparison failed: {e}")
        return None

def main():
    print("🚀 Multi-Service Document Extraction Comparison")
    print("=" * 70)
    
    if not check_api_keys():
        return
    
    # Check if test files exist
    missing_files = [f for f in TEST_FILES if not os.path.exists(f)]
    if missing_files:
        print(f"❌ Missing files: {', '.join(missing_files)}")
        print(f"💡 Create test files or update TEST_FILES list in the script")
        return
    
    print(f"✅ Found all test files: {', '.join(TEST_FILES)}")
    
    # Display services to be tested
    print(f"🤖 Services to test:")
    for service in SERVICES_TO_TEST:
        print(f"  - {service['name']}")
    print()
    
    all_results = {}
    
    for file_path in TEST_FILES:
        print(f"📄 Processing: {file_path}")
        print("-" * 50)
        
        file_results = {}
        
        # Test each service
        for service_config in SERVICES_TO_TEST:
            try:
                # Add small delay between requests to be respectful
                time.sleep(1)
                
                # Get the extraction function
                if service_config['function'] == 'azure_extraction':
                    extracted_text = azure_extraction(file_path)
                elif service_config['function'] == 'mistral_extraction':
                    extracted_text = mistral_extraction(file_path)
                elif service_config['function'] == 'textract_extraction':
                    extracted_text = textract_extraction(file_path)
                else:
                    print(f"  ❌ Unknown service function: {service_config['function']}")
                    continue
                
                print(extracted_text, 'extracted text')
                if extracted_text and extracted_text.strip():
                    dashboard_url = compare_with_cardinal(file_path, extracted_text, service_config['name'])
                    file_results[service_config['name']] = {
                        'status': 'success',
                        'dashboard_url': dashboard_url
                    }
                else:
                    print(f"  ⚠️  Skipping {service_config['name']} comparison - no content extracted")
                    file_results[service_config['name']] = {
                        'status': 'no_content',
                        'dashboard_url': None
                    }
                    
            except Exception as e:
                print(f"  ❌ {service_config['name']} processing failed: {e}")
                file_results[service_config['name']] = {
                    'status': 'failed',
                    'dashboard_url': None
                }
        
        all_results[file_path] = file_results
        print()
    
    # Summary
    print("📋 COMPARISON SUMMARY")
    print("=" * 70)
    
    for file_path, results in all_results.items():
        print(f"\n📄 {file_path}:")
        for service_name, result in results.items():
            if result['status'] == 'success' and result['dashboard_url']:
                print(f"  ✅ {service_name}: {result['dashboard_url']}")
            elif result['status'] == 'no_content':
                print(f"  ⚠️  {service_name}: No content extracted")
            else:
                print(f"  ❌ {service_name}: Failed")
    
    # Success rate summary
    print(f"\n📊 SUCCESS RATES:")
    print("-" * 30)
    
    total_tests = len(TEST_FILES)
    for service_config in SERVICES_TO_TEST:
        service_name = service_config['name']
        successes = sum(1 for file_results in all_results.values() 
                       if file_results[service_name]['status'] == 'success')
        success_rate = (successes / total_tests) * 100
        print(f"  {service_name}: {successes}/{total_tests} ({success_rate:.1f}%)")

if __name__ == "__main__":
    main()