# test_api.py
import requests

BASE_URL = "http://localhost:8000"

def test_health():
    try:
        response = requests.get(f"{BASE_URL}/health")
        print("✅ Health check:", response.json())
    except Exception as e:
        print(f"❌ Error: {e}")

def test_districts():
    response = requests.get(f"{BASE_URL}/districts?pilot=fi")
    print("📋 Distritos Finlandia:", response.json())

def test_resilience():
    response = requests.get(f"{BASE_URL}/resilience/kallio?pilot=fi")
    print("🏘️ Resiliencia Kallio:", response.json())

def test_pilot():
    response = requests.get(f"{BASE_URL}/pilot/fi")
    print("🇫🇮 Info Finlandia:", response.json())

def test_query():
    response = requests.get(
        f"{BASE_URL}/query",
        params={"q": "social housing zones near metro stations in Helsinki"}
    )
    print("🔍 Query:", response.json())

if __name__ == "__main__":
    print("="*50)
    test_health()
    print("\n" + "="*50)
    test_districts()
    print("\n" + "="*50)
    test_pilot()
    print("\n" + "="*50)
    test_resilience()
    print("\n" + "="*50)
    test_query()