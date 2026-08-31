import os
from typing import Any

from selenium import webdriver
from selenium.webdriver.chrome.options import Options


class BrowserController:
    def __init__(self, width: int, height: int) -> None:
        options = Options()
        options.add_argument("--start-maximized")
        options.add_argument("--force-device-scale-factor=1")
        proxy_server = os.environ.get("CHROME_PROXY_SERVER")
        if proxy_server:
            options.add_argument(f"--proxy-server={proxy_server}")
        proxy_bypass = os.environ.get("CHROME_PROXY_BYPASS_LIST")
        if proxy_bypass:
            options.add_argument(f"--proxy-bypass-list={proxy_bypass}")
        if os.environ.get("CHROME_IGNORE_CERT_ERRORS", "").lower() in {"1", "true", "yes"}:
            options.add_argument("--ignore-certificate-errors")
        options.set_capability("goog:loggingPrefs", {"performance": "ALL"})
        options.add_experimental_option("perfLoggingPrefs", {"enableNetwork": True})
        self.driver: Any = webdriver.Chrome(options=options)
        self.driver.set_window_size(width, height)
        self.driver.execute_script("document.body && (document.body.style.zoom='100%')")

    def close(self) -> None:
        self.driver.quit()
