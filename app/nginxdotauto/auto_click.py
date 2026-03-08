#!/usr/bin/env python3
"""
Auto Click Script
A comprehensive auto-clicking tool with web automation and coordinate-based clicking.
"""

import argparse
import asyncio
import json
import sys
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

try:
    from playwright.async_api import Browser, Page, async_playwright

    PLAYWRIGHT_AVAILABLE = True
except ImportError:
    PLAYWRIGHT_AVAILABLE = False
    print("Warning: Playwright not available. Web automation features disabled.")


class ClickType(Enum):
    """Types of clicks supported"""

    SINGLE = "single"
    DOUBLE = "double"
    RIGHT = "right"


@dataclass
class ClickConfig:
    """Configuration for auto-clicking"""

    x: int | None = None
    y: int | None = None
    url: str | None = None
    selector: str | None = None
    click_type: ClickType = ClickType.SINGLE
    delay: float = 1.0
    count: int = 1
    headless: bool = True
    timeout: int = 30000


class AutoClicker:
    """Main auto-clicker class"""

    def __init__(self, config: ClickConfig):
        self.config = config
        self.browser: Browser | None = None
        self.page: Page | None = None

    async def __aenter__(self):
        if self.config.url and PLAYWRIGHT_AVAILABLE:
            self.playwright = await async_playwright().start()
            self.browser = await self.playwright.chromium.launch(
                headless=self.config.headless
            )
            self.page = await self.browser.new_page()
            await self.page.goto(self.config.url, timeout=self.config.timeout)
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.browser:
            await self.browser.close()
        if hasattr(self, "playwright"):
            await self.playwright.stop()

    async def click_coordinates(self, x: int, y: int):
        """Click at specific coordinates using system calls"""
        try:
            # For macOS, use osascript
            if sys.platform == "darwin":
                script = f"""
                tell application "System Events"
                    set {{x, y}} to {{{x}, {y}}}
                    click at {{x, y}}
                end tell
                """
                import subprocess

                subprocess.run(["osascript", "-e", script], check=True)
                return True
        except Exception as e:
            print(f"Error clicking coordinates ({x}, {y}): {e}")
            return False

        print(f"Coordinate clicking not supported on {sys.platform}")
        return False

    async def click_web_element(self, selector: str):
        """Click on web element using playwright"""
        if not self.page:
            raise ValueError("No web page loaded. Use url parameter.")

        try:
            # Wait for element to be visible
            await self.page.wait_for_selector(selector, timeout=self.config.timeout)

            # Perform click based on type
            if self.config.click_type == ClickType.SINGLE:
                await self.page.click(selector)
            elif self.config.click_type == ClickType.DOUBLE:
                await self.page.dblclick(selector)
            elif self.config.click_type == ClickType.RIGHT:
                await self.page.click(selector, button="right")

            return True

        except Exception as e:
            print(f"Error clicking element '{selector}': {e}")
            return False

    async def click_web_coordinates(self, x: int, y: int):
        """Click at coordinates on web page"""
        if not self.page:
            raise ValueError("No web page loaded. Use url parameter.")

        try:
            if self.config.click_type == ClickType.SINGLE:
                await self.page.mouse.click(x, y)
            elif self.config.click_type == ClickType.DOUBLE:
                await self.page.mouse.dblclick(x, y)
            elif self.config.click_type == ClickType.RIGHT:
                await self.page.mouse.click(x, y, button="right")

            return True

        except Exception as e:
            print(f"Error clicking web coordinates ({x}, {y}): {e}")
            return False

    async def auto_click(self):
        """Execute auto-clicking based on configuration"""
        print(
            f"Starting auto-click: {self.config.count} clicks with {self.config.delay}s delay"
        )

        success_count = 0

        for i in range(self.config.count):
            print(f"Click {i + 1}/{self.config.count}")

            success = False

            # Web-based clicking
            if self.config.url:
                if self.config.selector:
                    success = await self.click_web_element(self.config.selector)
                elif self.config.x is not None and self.config.y is not None:
                    success = await self.click_web_coordinates(
                        self.config.x, self.config.y
                    )
                else:
                    print(
                        "Error: For web clicking, provide either selector or coordinates"
                    )
                    break

            # System-based coordinate clicking
            elif self.config.x is not None and self.config.y is not None:
                success = await self.click_coordinates(self.config.x, self.config.y)

            else:
                print(
                    "Error: Provide either URL with selector/coordinates or system coordinates"
                )
                break

            if success:
                success_count += 1

            # Wait before next click (except for last click)
            if i < self.config.count - 1:
                await asyncio.sleep(self.config.delay)

        print(f"Completed: {success_count}/{self.config.count} successful clicks")
        return success_count


class ConfigManager:
    """Manage click configurations"""

    @staticmethod
    def save_config(config: ClickConfig, filename: str):
        """Save configuration to JSON file"""
        config_dict = {
            "x": config.x,
            "y": config.y,
            "url": config.url,
            "selector": config.selector,
            "click_type": config.click_type.value,
            "delay": config.delay,
            "count": config.count,
            "headless": config.headless,
            "timeout": config.timeout,
        }

        with open(filename, "w") as f:
            json.dump(config_dict, f, indent=2)
        print(f"Configuration saved to {filename}")

    @staticmethod
    def load_config(filename: str) -> ClickConfig:
        """Load configuration from JSON file"""
        with open(filename) as f:
            config_dict = json.load(f)

        return ClickConfig(
            x=config_dict.get("x"),
            y=config_dict.get("y"),
            url=config_dict.get("url"),
            selector=config_dict.get("selector"),
            click_type=ClickType(config_dict.get("click_type", "single")),
            delay=config_dict.get("delay", 1.0),
            count=config_dict.get("count", 1),
            headless=config_dict.get("headless", True),
            timeout=config_dict.get("timeout", 30000),
        )


async def main():
    """Main function with CLI interface"""
    parser = argparse.ArgumentParser(description="Auto Click Script")

    # Basic options
    parser.add_argument("--x", type=int, default=0, help="X coordinate")
    parser.add_argument("--y", type=int, default=0, help="Y coordinate")
    parser.add_argument("--url", help="Web page URL")
    parser.add_argument("--selector", help="CSS selector for web element")
    parser.add_argument(
        "--click-type",
        choices=["single", "double", "right"],
        default="single",
        help="Type of click",
    )
    parser.add_argument(
        "--delay", type=float, default=30.0, help="Delay between clicks in seconds"
    )
    parser.add_argument("--count", type=int, default=1000, help="Number of clicks")
    parser.add_argument(
        "--headless", action="store_true", help="Run browser in headless mode"
    )
    parser.add_argument(
        "--timeout", type=int, default=30000, help="Timeout in milliseconds"
    )

    # Config file options
    parser.add_argument("--save-config", help="Save configuration to file")
    parser.add_argument("--load-config", help="Load configuration from file")

    # Interactive mode
    parser.add_argument(
        "--interactive", action="store_true", help="Run in interactive mode"
    )

    args = parser.parse_args()

    # Load config from file if specified
    if args.load_config:
        if not Path(args.load_config).exists():
            print(f"Config file {args.load_config} not found")
            return
        config = ConfigManager.load_config(args.load_config)
    else:
        # Create config from command line arguments
        config = ClickConfig(
            x=args.x,
            y=args.y,
            url=args.url,
            selector=args.selector,
            click_type=ClickType(args.click_type),
            delay=args.delay,
            count=args.count,
            headless=args.headless,
            timeout=args.timeout,
        )

    # Save config if requested
    if args.save_config:
        ConfigManager.save_config(config, args.save_config)
        return

    # Interactive mode
    if args.interactive:
        config = await interactive_setup()

    # Validate configuration
    if not validate_config(config):
        return

    # Execute auto-clicking
    async with AutoClicker(config) as clicker:
        await clicker.auto_click()


async def interactive_setup() -> ClickConfig:
    """Interactive setup for auto-clicking"""
    print("\n=== Auto Click Interactive Setup ===")

    # Choose click mode
    print("\n1. Web page clicking (requires URL)")
    print("2. System coordinate clicking")
    mode = input("Choose mode (1 or 2): ").strip()

    config = ClickConfig()

    if mode == "1":
        # Web mode
        config.url = input("Enter URL: ").strip()

        print("\n1. Click by CSS selector")
        print("2. Click by coordinates on page")
        web_mode = input("Choose web click mode (1 or 2): ").strip()

        if web_mode == "1":
            config.selector = input("Enter CSS selector: ").strip()
        else:
            config.x = int(input("Enter X coordinate: "))
            config.y = int(input("Enter Y coordinate: "))

        headless = input("Run browser in headless mode? (y/n): ").strip().lower()
        config.headless = headless in ["y", "yes"]

    else:
        # System mode
        config.x = int(input("Enter X coordinate: "))
        config.y = int(input("Enter Y coordinate: "))

    # Common settings
    click_type = (
        input("Click type (single/double/right) [single]: ").strip() or "single"
    )
    config.click_type = ClickType(click_type)

    delay = input("Delay between clicks (seconds) [1.0]: ").strip()
    config.delay = float(delay) if delay else 1.0

    count = input("Number of clicks [1]: ").strip()
    config.count = int(count) if count else 1

    return config


def validate_config(config: ClickConfig) -> bool:
    """Validate click configuration"""
    if config.url:
        if not PLAYWRIGHT_AVAILABLE:
            print("Error: Playwright not available for web clicking")
            return False

        if not config.selector and (config.x is None or config.y is None):
            print("Error: For web clicking, provide either selector or coordinates")
            return False

    elif config.x is None or config.y is None:
        print("Error: For system clicking, provide both X and Y coordinates")
        return False

    if config.count <= 0:
        print("Error: Click count must be positive")
        return False

    if config.delay < 0:
        print("Error: Delay cannot be negative")
        return False

    return True


def print_help():
    """Print usage examples"""
    print("""
Auto Click Script Usage Examples:

1. Click at system coordinates (100, 200) 5 times with 2 second delay:
   python auto_click.py --x 100 --y 200 --count 5 --delay 2

2. Click button on web page:
   python auto_click.py --url "https://example.com" --selector "#button-id" --count 3

3. Right-click at coordinates on web page:
   python auto_click.py --url "https://example.com" --x 300 --y 400 --click-type right

4. Interactive mode:
   python auto_click.py --interactive

5. Save configuration:
   python auto_click.py --x 100 --y 200 --count 5 --save-config my_config.json

6. Load and use saved configuration:
   python auto_click.py --load-config my_config.json

7. Double-click with browser visible:
   python auto_click.py --url "https://example.com" --selector ".item" --click-type double --headless
""")


if __name__ == "__main__":
    asyncio.run(main())
