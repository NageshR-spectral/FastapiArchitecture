import asyncio

class SMSService:
    async def send(self, recipient: str, message: str):
        await asyncio.sleep(0.1)
        print(f"[SMSService] Sent to {recipient}: {message}")
