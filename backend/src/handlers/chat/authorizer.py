from common.auth import websocket_authorizer_handler


def handler(event, context):
    """Lambda authorizer for WebSocket API Gateway $connect route."""
    return websocket_authorizer_handler(event, context)
