import json
import time
import sys
import pandas as pd
import os

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager



# =========================
# 1. VALIDATING ARGUMENT
# =========================
if len(sys.argv) < 2:
    print("Please provide a config file")
    sys.exit()

config_path = sys.argv[1]

print(f"Using config: {config_path}")


# =========================
# 2. READ CONFIG
# =========================
with open(config_path) as f:
    config = json.load(f)

url = config["url"]
output = config["output"]
source = config["source"]
category = config["category"]


# =========================
# 3. INICIALIZAR DRIVER
# =========================
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager

options = webdriver.ChromeOptions()

# Evitar detección
options.add_argument("--disable-blink-features=AutomationControlled")

# Idioma USA
options.add_argument("--lang=en-US")

# User-Agent real
options.add_argument(
    "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)

service = Service(ChromeDriverManager().install())
driver = webdriver.Chrome(service=service, options=options)

print("Opening page...")
# Ir primero a Amazon home
driver.get("https://www.amazon.com")
time.sleep(3)
country = config.get("country")
# Abrir selector de ubicación
try:
    driver.find_element(By.ID, "nav-global-location-popover-link").click()
    time.sleep(2)

    
    zip_box = driver.find_element(By.ID, "GLUXZipUpdateInput")
    zip_box.clear()
    zip_code = config.get("zip_code")
    if zip_code:
        zip_box.send_keys(zip_code)
    
    driver.find_element(By.ID, "GLUXZipUpdate").click()
    time.sleep(3)

    # Confirmar cambio
    try:
        driver.find_element(By.NAME, "glowDoneButton").click()
        time.sleep(3)
    except:
        pass

except:
    print("Could not set location")

# 🔥 MUY IMPORTANTE: recargar
    
driver.get(config["base_url"])
time.sleep(3)

# Scroll hacia abajo
for i in range(3):
    driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
    time.sleep(2)

# =========================
# 4. PAGINATION + FIND PRODUCTS
# =========================
data = []

page = 1

while True:
    print(f"Scraping page {page}")

    paginated_url = f"{url}&page={page}"
    driver.get(paginated_url)

    time.sleep(5)

    for i in range(2):
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(2)

    products = driver.find_elements(
        By.CSS_SELECTOR,
        "div.s-result-item[data-component-type='s-search-result']"
    )

    print(f"Found {len(products)} products on page {page}")

    for p in products:
        try:
            # -------------------------
            # NAME & PRICE
            # -------------------------
            name = p.find_element(By.CSS_SELECTOR, "h2").get_attribute("aria-label")
            price = None

            whole = p.find_elements(By.CSS_SELECTOR, "span.a-price-whole")
            fraction = p.find_elements(By.CSS_SELECTOR, "span.a-price-fraction")

            if whole:
                price = whole[0].text

                if fraction:
                    price = price + "." + fraction[0].text
            # -------------------------
            # EXTRA FEATURES
            # -------------------------

            brand = None
            display_size = None
            memory = None
            color = None

            try:
                label_elements = p.find_elements(By.XPATH, ".//span[@class='a-color-secondary']")

                for lbl in label_elements:
                    try:
                        label_text = lbl.text.strip().lower()

                        value_element = lbl.find_element(
                            By.XPATH,
                            "./following::span[@class='a-text-bold'][1]"
                        )

                        value_text = value_element.text.strip().lower()

                        if "display size" in label_text:
                            display_size = value_text

                        elif "memory" in label_text:
                            memory = value_text

                        elif "color" in label_text:
                            color = value_text

                        elif "brand" in label_text:
                            brand = value_text

                    except:
                        continue
            except:
                pass
            # -------------------------
            # BRAND desde el nombre
            # -------------------------
            # Fallback brand (only if not found in specs)
            if not brand:
                name_lower = name.lower()

                if "samsung" in name_lower:
                    brand = "Samsung"
                elif "apple" in name_lower or "iphone" in name_lower:
                    brand = "Apple"
                elif "xiaomi" in name_lower:
                    brand = "Xiaomi"
                elif "motorola" in name_lower:
                    brand = "Motorola"
                elif "google" in name_lower:
                    brand = "Google"
                else:
                    brand = "Other"
            # -------------------------
            # SAVE
            # -------------------------
            data.append({
                "product": name,
                "price": price,
                "display_size": display_size,
                "memory": memory,
                "color": color,
                "brand": brand,
                "source": source,
                "category": category,
                "country": country,
                "zip_code": zip_code,
                "date": pd.Timestamp.today().strftime("%Y-%m-%d")
            })

        except Exception as e:
            print("ERROR:", e)

    # 🔥 DETECTAR FIN
    try:
        next_button = driver.find_element(By.CSS_SELECTOR, "a.s-pagination-next")
        classes = next_button.get_attribute("class")

        if "s-pagination-disabled" in classes:
            print("Last page reached. Stopping.")
            break

    except:
        print("Next button not found. Stopping.")
        break

    page += 1

# =========================
# 6. CREATE DATAFRAME
# =========================
df = pd.DataFrame(data)
df = df.drop_duplicates(subset=["product"])
print(f"Extracted {len(df)} valid records")

# =========================
# 7. SAVE CSV
# =========================

# Ensure output directory exists
output_dir = os.path.dirname(output)
os.makedirs(output_dir, exist_ok=True)

df.to_csv(output, index=False)

print(f"Data saved to {output}")


# =========================
# 8. CLOSE DRIVER
# =========================
driver.quit()

print("Scraping completed!")