"""Playwright UI, API and integration tests with isolated test data."""
import os
import threading
import unittest
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from app import TicketServer

class QualityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pw = sync_playwright().start()
        cls.addClassCleanup(cls.pw.stop)
        kind = os.getenv("BROWSER", "chromium")
        browser_type = getattr(cls.pw, kind)
        launch_options = {}
        if os.getenv("CHROMIUM_EXECUTABLE") and kind == "chromium":
            launch_options["executable_path"] = os.environ["CHROMIUM_EXECUTABLE"]
        cls.browser = browser_type.launch(**launch_options)
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        self.server = TicketServer(("127.0.0.1", 0))
        thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(thread.join, 3)
        self.addCleanup(self.server.shutdown)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        self.context = self.browser.new_context(base_url=self.url)
        self.context.tracing.start(screenshots=True, snapshots=True, sources=True)
        self.addCleanup(self.context.close)
        self.addCleanup(self.save_trace)
        self.page = self.context.new_page()
        self.api = self.context.request

    def save_trace(self):
        # Save a trace for any execution, so CI can publish debugging evidence.
        Path("artifacts").mkdir(exist_ok=True)
        self.context.tracing.stop(path=f"artifacts/{self._testMethodName}.zip")

    def create_ui(self, title, priority="High"):
        self.page.get_by_label("Ticket title").fill(title)
        self.page.get_by_label("Priority", exact=True).select_option(priority)
        self.page.get_by_role("button", name="Create ticket").click()
        expect(self.page.get_by_role("status")).to_have_text("Ticket created.")
        return self.page.get_by_test_id("ticket").filter(has_text=title)

    def seed(self, title="API ticket", priority="Medium"):
        response = self.api.post("/api/tickets", data={"title": title, "priority": priority})
        self.assertEqual(response.status, 201)
        return response.json()

    def test_ui_creates_ticket(self):
        self.page.goto("/")
        row = self.create_ui("Login error")
        expect(row).to_contain_text("High · Open")
        expect(self.page.get_by_label("Ticket title")).to_have_value("")

    def test_ui_required_title(self):
        self.page.goto("/")
        self.page.get_by_role("button", name="Create ticket").click()
        expect(self.page.get_by_role("status")).to_contain_text("Title must contain")
        expect(self.page.get_by_text("No tickets to display.")).to_be_visible()
        self.assertEqual(self.api.get("/api/tickets").json(), [])

    def test_ui_resolve_and_reopen(self):
        self.page.goto("/")
        row = self.create_ui("Network issue")
        row.get_by_role("button", name="Resolve").click()
        expect(row).to_contain_text("Resolved")
        row.get_by_role("button", name="Reopen").click()
        expect(row).to_contain_text("High · Open")

    def test_ui_filter(self):
        first = self.seed("First request")
        self.seed("Second request")
        self.assertEqual(self.api.patch(f"/api/tickets/{first['id']}", data={"status":"Resolved"}).status, 200)
        self.page.goto("/")
        self.page.get_by_label("Filter by status").select_option("Resolved")
        expect(self.page.get_by_test_id("ticket")).to_have_count(1)
        expect(self.page.get_by_test_id("ticket")).to_contain_text("First request")
        self.page.get_by_label("Filter by status").select_option("Open")
        expect(self.page.get_by_test_id("ticket")).to_have_count(1)
        expect(self.page.get_by_test_id("ticket")).to_contain_text("Second request")

    def test_ui_api_persistence(self):
        self.page.goto("/")
        self.create_ui("Shared state")
        ticket = self.api.get("/api/tickets").json()[0]
        self.assertEqual(ticket["title"], "Shared state")
        self.assertEqual(self.api.patch(f"/api/tickets/{ticket['id']}", data={"status":"Resolved"}).status, 200)
        self.page.reload()
        expect(self.page.get_by_test_id("ticket")).to_contain_text("Resolved")

    def test_responsive_layout(self):
        self.page.set_viewport_size({"width":390,"height":844})
        self.page.goto("/")
        expect(self.page.get_by_role("heading", name="Relay Support Desk")).to_be_visible()
        expect(self.create_ui("Mobile request", "Low")).to_contain_text("Low · Open")

class ApiTests(unittest.TestCase):
    """HTTP tests use Playwright APIRequestContext without a browser."""
    def setUp(self):
        self.server = TicketServer(("127.0.0.1", 0))
        thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(thread.join, 3)
        self.addCleanup(self.server.shutdown)
        self.pw = sync_playwright().start()
        self.addCleanup(self.pw.stop)
        self.api = self.pw.request.new_context(base_url=f"http://127.0.0.1:{self.server.server_port}")
        self.addCleanup(self.api.dispose)

    def seed(self, title="API ticket", priority="Medium"):
        response = self.api.post("/api/tickets", data={"title": title, "priority": priority})
        self.assertEqual(response.status, 201)
        return response.json()

    def test_api_create_and_list(self):
        created = self.seed("API validation", "Low")
        self.assertEqual(created["status"], "Open")
        response = self.api.get("/api/tickets")
        self.assertEqual(response.status, 200)
        self.assertEqual(response.json(), [created])

    def test_api_invalid_payloads(self):
        for body in ({"title":"", "priority":"Low"}, {"title":"x"*101, "priority":"High"},
                     {"title":"valid", "priority":"Urgent"}):
            with self.subTest(body=body):
                self.assertEqual(self.api.post("/api/tickets", data=body).status, 400)
        self.assertEqual(self.api.get("/api/tickets").json(), [])

    def test_api_missing_and_invalid_status(self):
        self.assertEqual(self.api.patch("/api/tickets/999", data={"status":"Resolved"}).status, 404)
        created = self.seed()
        self.assertEqual(self.api.patch(f"/api/tickets/{created['id']}", data={"status":"Unknown"}).status, 400)


if __name__ == "__main__":
    unittest.main(verbosity=2)
