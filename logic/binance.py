import asyncio
import json
import logging

import websockets
from channels.layers import get_channel_layer

from logic.redis_client import store_price

logger = logging.getLogger('logic.binance')

BINANCE_WS_URL = 'wss://stream.binance.com:9443/ws/btcusdt@trade/ethusdt@trade/solusdt@trade'

SYMBOL_MAP = {
    'BTCUSDT': 'btc',
    'ETHUSDT': 'eth',
    'SOLUSDT': 'sol',
}


async def binance_feed():
    channel_layer = get_channel_layer()
    backoff = 1

    while True:
        try:
            async with websockets.connect(BINANCE_WS_URL) as ws:
                logger.info('Connected to Binance WebSocket')
                backoff = 1

                async for message in ws:
                    data = json.loads(message)
                    symbol = data.get('s', '')
                    coin = SYMBOL_MAP.get(symbol)
                    if coin is None:
                        continue

                    price = float(data['p'])
                    timestamp = data['T']

                    await asyncio.to_thread(store_price, coin, price, timestamp)

                    await channel_layer.group_send('prices', {
                        'type': 'price.update',
                        'coin': coin,
                        'price': price,
                        'timestamp': timestamp,
                    })

        except Exception as e:
            logger.warning(f'Binance WS disconnected: {e}. Reconnecting in {backoff}s...')
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 60)
