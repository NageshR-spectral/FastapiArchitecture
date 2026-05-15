import asyncio

class EmailService:
    async def send(self, recipient: str, message: str):
        await asyncio.sleep(0.1)
        print(f"[EmailService] Sent to {recipient}: {message}")
