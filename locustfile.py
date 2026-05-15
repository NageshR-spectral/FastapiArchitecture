from locust import HttpUser, task, between, SequentialTaskSet
import random
import uuid

class BdxUserBehavior(SequentialTaskSet):
    """
    Simulates a specific user workflow: 
    1. Trigger File Read -> 2. Check Status List -> 3. Approve (Hypothetical)
    """

    def on_start(self):
        self.current_file_name = f"loadtest_file_{uuid.uuid4()}.csv"
        self.dummy_schema_id = "test-schema-id-123"

    @task
    def trigger_input_file_read(self):
        """
        Hits POST /readinputfile
        Based on your code: `async def read_input_file(source: str, ...)` 
        FastAPI treats 'source' as a Query Parameter by default unless Form(...) is used.
        """
        # Sending as Query Param because your code defined `source: str` (not Form)
        response = self.client.post(
            "/readinputfile", 
            params={"source": self.current_file_name},
            name="/readinputfile"
        )
        
        # If your API actually expects JSON/Form, swap to:
        # self.client.post("/readinputfile", json={"source": self.current_file_name})
        # self.client.post("/readinputfile", data={"source": self.current_file_name})

    @task
    def check_file_status_list(self):
        """Hits GET /filestatuslist"""
        self.client.get("/filestatuslist", name="/filestatuslist")

    @task
    def stop(self):
        self.interrupt()

class AdminUser(HttpUser):
    # Wait between 1-3 seconds between tasks
    wait_time = between(1, 3)
    
    # ---------------------------------------------------------
    # General API Health Tasks (High Frequency)
    # ---------------------------------------------------------
    @task(1)
    def heartbeat(self):
        self.client.get("/heartbeat", name="/heartbeat")

    @task(2)
    def get_logs(self):
        # We use stream=True to avoid downloading the whole file content in load test
        with self.client.get("/get_logs", stream=True, name="/get_logs",catch_response=True) as response:
            if response.status_code == 404:
                # 404 is expected if log file doesn't exist yet, don't mark as failure
                response.success()

    # ---------------------------------------------------------
    # File Ingestion Triggers (Medium Frequency)
    # ---------------------------------------------------------
    # @task(3)
    # def trigger_excel_read(self):
    #     filename = f"loadtest_{random.randint(1,1000)}.xlsx"
    #     self.client.post(
    #         "/readexcelfile", 
    #         params={"source": filename}, 
    #         name="/readexcelfile"
    #     )

    # @task(3)
    # def trigger_json_read(self):
    #     filename = f"loadtest_{random.randint(1,1000)}.json"
    #     self.client.post(
    #         "/readjsonfile", 
    #         params={"source": filename}, 
    #         name="/readjsonfile"
    #     )

    # ---------------------------------------------------------
    # Status & Approvals (Specific Logic)
    # ---------------------------------------------------------
    @task(3)
    def get_specific_file_status_by_id(self):
        # Using a dummy ID or one known to exist in your test DB
        dummy_id = "5411d76e-33ba-49cf-aa9f-7dfd64a84cbd" 
        self.client.get(f"/filestatus/{dummy_id}", name="/filestatus/{id}")

    @task(4)
    def get_specific_file_status(self):
        self.client.get(f"/filestatuslist", name="/filestatuslist")

    # @task(1)
    # def user_approve_schema(self):
    #     # Your code: file_schema_id: str = Form(...)
    #     # This requires 'data=' for Form-Encoded input
    #     self.client.post(
    #         "/approvefileschema", 
    #         data={"file_schema_id": "dummy-schema-id"},
    #         name="/approvefileschema"
    #     )

    # @task(1)
    # def admin_approve_schema(self):
    #     self.client.post(
    #         "/adminapproveschema", 
    #         data={"file_schema_id": "dummy-admin-schema-id"},
    #         name="/adminapproveschema"
    #     )

    # ---------------------------------------------------------
    # Complex Workflows
    # ---------------------------------------------------------
    # Uncomment this if you want to simulate user journey sequences
    # tasks = {BdxUserBehavior: 1}