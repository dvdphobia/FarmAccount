import time
import os
import shutil
import random
import requests
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from AccountCreation import AccountCreation
from AccountValidator import AccountValidator

WEBSHARE_TOKEN = "sztqhch7fahbviboukgvbvibs9ga6w81j94ey3xx"
PROXY_LIST_CACHE = []

def get_proxies():
    """Fetches the pool of proxies globally so we only query the API once."""
    global PROXY_LIST_CACHE
    if not PROXY_LIST_CACHE:
        try:
            r = requests.get(
                "https://proxy.webshare.io/api/v2/proxy/list/?mode=direct&page=1&page_size=50",
                headers={"Authorization": f"Token {WEBSHARE_TOKEN}"}
            )
            if r.status_code == 200:
                PROXY_LIST_CACHE = r.json().get('results', [])
        except Exception as e:
            print(f"Failed to fetch proxies: {e}")
    return PROXY_LIST_CACHE

def setup_proxy_extension(device_id, proxy):
    """Generates a temporary Chrome extension uniquely bound to this thread's proxy auth."""
    proxy_host = proxy['proxy_address']
    proxy_port = proxy['port']
    proxy_user = proxy['username']
    proxy_pass = proxy['password']
    
    ext_dir = os.path.abspath(f"./chrome_profile/proxy_ext_{device_id}")
    if os.path.exists(ext_dir):
        shutil.rmtree(ext_dir)
    os.makedirs(ext_dir)
    
    manifest_json = '''{
        "version": "1.0.0",
        "manifest_version": 2,
        "name": "Chrome Proxy",
        "permissions": [
            "proxy",
            "tabs",
            "unlimitedStorage",
            "storage",
            "<all_urls>",
            "webRequest",
            "webRequestBlocking"
        ],
        "background": {
            "scripts": ["background.js"]
        },
        "minimum_chrome_version":"22.0.0"
    }'''
    
    background_js = f'''
    var config = {{
        mode: "fixed_servers",
        rules: {{
          singleProxy: {{
            scheme: "http",
            host: "{proxy_host}",
            port: parseInt({proxy_port})
          }},
          bypassList: ["localhost"]
        }}
      }};
    chrome.proxy.settings.set({{value: config, scope: "regular"}}, function() {{}});
    function callbackFn(details) {{
        return {{
            authCredentials: {{
                username: "{proxy_user}",
                password: "{proxy_pass}"
            }}
        }};
    }}
    chrome.webRequest.onAuthRequired.addListener(
            callbackFn,
            {{urls: ["<all_urls>"]}},
            ['blocking']
    );'''
    
    with open(os.path.join(ext_dir, "manifest.json"), "w") as f:
        f.write(manifest_json)
    with open(os.path.join(ext_dir, "background.js"), "w") as f:
        f.write(background_js)
        
    return ext_dir

def run_device(device_id, user_data, debug=False, mode="create"):
    chrome_options = Options()
    chrome_options.add_argument("--app=data:,") # Hide tabs and address bar
    
    # Isolate session profiles per thread to maintain distinct cookies/cache
    profile_dir = f"./chrome_profile/device_{device_id}"
    
    # Wipe old profile to ensure a completely fresh device each time
    if os.path.exists(profile_dir):
        try:
            shutil.rmtree(profile_dir)
            print(f"[Device {device_id}] Wiped old Chrome profile for a clean slate...")
        except Exception:
            pass
            
    chrome_options.add_argument(f"--user-data-dir={profile_dir}")
    
    # Securely Fetch & Assign Proxy Profile Context
    proxies = get_proxies()
    if proxies:
        selected_proxy = proxies[device_id % len(proxies)] # Stagger them evenly across threads
        ext_dir = setup_proxy_extension(device_id, selected_proxy)
        chrome_options.add_argument(f"--load-extension={ext_dir}")
        print(f"[Device {device_id}] Routed through Webshare Proxy: {selected_proxy['proxy_address']}:{selected_proxy['port']}")

    # Device Spoofing: Disable standard automation flags and hide WebDriver trace
    chrome_options.add_argument("--disable-blink-features=AutomationControlled")
    chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
    chrome_options.add_experimental_option("useAutomationExtension", False)
    
    if debug:
        chrome_options.add_argument("--auto-open-devtools-for-tabs")
        chrome_options.add_experimental_option("prefs", {
            "devtools.preferences.currentDockState": '"undocked"'
        })
    
    # Initialize the Chrome driver
    print(f"[Device {device_id}] Starting Chrome...")
    driver = webdriver.Chrome(options=chrome_options)

    # Device Spoofing: Inject JS fingerprint overrides before any page loads
    driver.execute_cdp_cmd('Page.addScriptToEvaluateOnNewDocument', {
        'source': '''
            Object.defineProperty(navigator, 'webdriver', { get: () => false });
            Object.defineProperty(navigator, 'platform', { get: () => 'iPhone' });
            Object.defineProperty(navigator, 'deviceMemory', { get: () => 4 });
            Object.defineProperty(navigator, 'hardwareConcurrency', { get: () => 6 });
            Object.defineProperty(navigator, 'vendor', { get: () => 'Apple Computer, Inc.' });
            
            // Spoof WebGL VENDOR and RENDERER to hide Selenium's typical graphics outputs
            const getParameter = WebGLRenderingContext.prototype.getParameter;
            WebGLRenderingContext.prototype.getParameter = function(parameter) {
                if (parameter === 37445) return 'Apple Inc.'; // UNMASKED_VENDOR_WEBGL
                if (parameter === 37446) return 'Apple GPU';  // UNMASKED_RENDERER_WEBGL
                return getParameter(parameter);
            };
        '''
    })
    
    # Set the main window to phone size
    driver.set_window_size(320, 568)
    
    # Stagger windows on screen based on device_id so they don't overlap completely
    driver.set_window_position(device_id * 330, 0)
    
    # Setup mobile emulation via CDP so it ONLY affects the website, NOT DevTools
    driver.execute_cdp_cmd('Emulation.setDeviceMetricsOverride', {
        'width': 320,
        'height': 568,
        'deviceScaleFactor': 2,
        'mobile': True
    })
    driver.execute_cdp_cmd('Emulation.setUserAgentOverride', {
        'userAgent': 'Mozilla/5.0 (iPhone; CPU iPhone OS 10_3_1 like Mac OS X) AppleWebKit/603.1.30 (KHTML, like Gecko) Version/10.0 Mobile/14E304 Safari/602.1',
        'platform': 'iPhone',
        'acceptLanguage': 'en-US,en;q=0.9'
    })
    driver.execute_cdp_cmd('Emulation.setTouchEmulationEnabled', {
        'enabled': True
    })
    
    try:
        if mode == "create":
            # Delegate to the AccountCreation class for specific site interactions
            account_creator = AccountCreation(driver, device_id, user_data)
            account_creator.create_account()
        elif mode == "validate":
            account_validator = AccountValidator(driver, device_id, user_data)
            account_validator.validate_account()
        elif mode == "manage":
            print(f"[Device {device_id}] Chrome Profile Manager opened! You can manually browse. Close the browser window to exit.")
            driver.get("https://m.facebook.com/")
            #driver.get("https://www.google.com/")
            while True:
                try:
                    # Halt the thread until the user decides to close the window
                    if not driver.window_handles:
                        break
                    time.sleep(1)
                except Exception:
                    break
    except Exception as e:
        print(f"[Device {device_id}] Error in run_device: {e}")
    finally:
        print(f"[Device {device_id}] Closing Chrome browser...")
        driver.quit()
