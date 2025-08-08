ORDER_DATA = {}
TRADER_REQUEST = {}


def register_datamap(name):
    def decorator(cls):
        ORDER_DATA[name] = cls
        return cls

    return decorator


def register_trader(name):
    def wrapper(cls):
        TRADER_REQUEST[name] = cls
        return cls

    return wrapper
