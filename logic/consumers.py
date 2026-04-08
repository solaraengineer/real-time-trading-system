import json

from channels.generic.websocket import AsyncWebsocketConsumer


class PriceConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        await self.channel_layer.group_add('prices', self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard('prices', self.channel_name)

    async def price_update(self, event):
        await self.send(text_data=json.dumps({
            'coin': event['coin'],
            'price': event['price'],
            'timestamp': event['timestamp'],
        }))
