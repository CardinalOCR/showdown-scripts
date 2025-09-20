# pip install openai requests python-dotenv Pillow
import os, requests, base64
from dotenv import load_dotenv
from openai import OpenAI
import time
from PIL import Image
import io

# Load environment variables
load_dotenv()

# API Keys
OPENROUTER_API_KEY = ""
CARDINAL_API_KEY =""

# Test files
TEST_FILES = ["handwriting.png", "tables.png", "annotations.png"]

# OpenRouter models to test
MODELS_TO_TEST = [
    {
        "name": "GPT-5",
        "model": "openai/gpt-5"
    },
    {
        "name": "Claude 4 Sonnet",
        "model": "anthropic/claude-sonnet-4"
    },
    {
        "name": "Gemini 2.5 Pro",
        "model": "google/gemini-2.5-pro"
    }
]

def check_api_keys():
    """Verify essential API keys are present"""
    keys = {
        "OPENROUTER_API_KEY": OPENROUTER_API_KEY,
        "CARDINAL_API_KEY": CARDINAL_API_KEY,
    }
    
    missing = [k for k, v in keys.items() if not v]
    if missing:
        print(f"❌ Missing essential API keys: {', '.join(missing)}")
        return False
    
    print(f"✅ API keys loaded successfully")
    return True

def encode_image_base64(image_path):
    """Convert image to base64"""
    with open(image_path, "rb") as image_file:
        return base64.b64encode(image_file.read()).decode('utf-8')

def get_openrouter_extraction(file_path, model_config):
    """Get extraction from OpenRouter model"""
    try:
        print(f"  🔸 Running {model_config['name']} extraction...")
        
        client = OpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=OPENROUTER_API_KEY,
        )
        
        # Encode image
        base64_image = encode_image_base64(file_path)
        
        # Prepare messages based on model capabilities
        messages = [
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": """Give me the text in Markdown. Do NOT give me any other text or comments, just the Markdown."""
                    },
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/png;base64,{base64_image}"
                        }
                    }
                ]
            }
        ]
        
        response = client.chat.completions.create(
            model=model_config["model"],
            messages=messages
        )
        
        return response.choices[0].message.content.strip()
        
    except Exception as e:
        print(f"    ❌ {model_config['name']} failed: {e}")
        return None

def compare_with_cardinal(file_path, baseline_text, model_name):
    """Send to Cardinal for comparison"""
    try:
        print(f"  📊 Comparing {model_name} with Cardinal...")
        
        compare_url = "https://api.trycardinal.ai/compare"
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
        print(f"    ✅ {model_name} vs Cardinal: {dashboard_url}")
        return dashboard_url
    except Exception as e:
        print(f"    ❌ Cardinal comparison failed: {e}")
        return None

def main():
    print("🚀 OpenRouter Multi-Model Document Extraction Comparison")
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
    
    # Display models to be tested
    print(f"🤖 Models to test:")
    for model in MODELS_TO_TEST:
        print(f"  - {model['name']} ({model['model']})")
    print()
    
    all_results = {}
    
    for file_path in TEST_FILES:
        print(f"📄 Processing: {file_path}")
        print("-" * 50)
        
        file_results = {}
        
        # Test each model
        for model_config in MODELS_TO_TEST:
            try:
                # Add small delay between requests to be respectful
                time.sleep(1)
                
                extracted_text = get_openrouter_extraction(file_path, model_config)

                print(extracted_text, 'extracted text!!')
                
                if extracted_text and extracted_text.strip():
                    dashboard_url = compare_with_cardinal(file_path, extracted_text, model_config['name'])
                    file_results[model_config['name']] = {
                        'status': 'success',
                        'dashboard_url': dashboard_url
                    }
                else:
                    print(f"  ⚠️  Skipping {model_config['name']} comparison - no content extracted")
                    file_results[model_config['name']] = {
                        'status': 'no_content',
                        'dashboard_url': None
                    }
                    
            except Exception as e:
                print(f"  ❌ {model_config['name']} processing failed: {e}")
                file_results[model_config['name']] = {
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
        for model_name, result in results.items():
            if result['status'] == 'success' and result['dashboard_url']:
                print(f"  ✅ {model_name}: {result['dashboard_url']}")
            elif result['status'] == 'no_content':
                print(f"  ⚠️  {model_name}: No content extracted")
            else:
                print(f"  ❌ {model_name}: Failed")
    
    # Success rate summary
    print(f"\n📊 SUCCESS RATES:")
    print("-" * 30)
    
    total_tests = len(TEST_FILES)
    for model_config in MODELS_TO_TEST:
        model_name = model_config['name']
        successes = sum(1 for file_results in all_results.values() 
                       if file_results[model_name]['status'] == 'success')
        success_rate = (successes / total_tests) * 100
        print(f"  {model_name}: {successes}/{total_tests} ({success_rate:.1f}%)")

if __name__ == "__main__":
    main()