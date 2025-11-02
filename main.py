import argparse
import json
import requests
import time
from concurrent.futures import ThreadPoolExecutor
from functools import wraps

COINBASE_API_URL = "https://api.exchange.coinbase.com/products/BTC-USD/book?level=2"
GEMINI_API_URL = "https://api.gemini.com/v1/book/BTCUSD"
COINBASE_RAW_JSON_DUMP = "Logs\\coinbase_order_book_dump.json"
COINBASE_OUTPUT_LIST_DUMP = "Logs\\coinbase_order_book_dump.txt"
GEMINI_RAW_JSON_DUMP = "Logs\\gemini_order_book_dump.json"
GEMINI_OUTPUT_LIST_DUMP = "Logs\\gemini_order_book_dump.txt"
MERGED_OUTPUT_LIST_DUMP = "Logs\\merged_order_book_dump.txt"


# common function to fetch JSON data from a URL with optional dumping to file
def fetch_json(url, headers=None, params=None, dump_json_file=None):
    try:
        response = requests.get(url, headers=headers, params=params)
        response.raise_for_status()
        if dump_json_file:
            open(dump_json_file, "w", encoding="utf-8").write(response.text)
        return response.json()
    except requests.exceptions.RequestException as e:
        print(f"Request failed: {e}")
        return None


# Rate limiter decorator for Coinbase to prevent rapid successive calls
def rate_limit_coinbase(min_interval_seconds):
    last_called = [0]  # mutable closure to track last call time

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            now = time.time()
            if now - last_called[0] < min_interval_seconds:
                print(
                    f"Skipped Coinbase call: called too recently ({now - last_called[0]:.2f}s ago)"
                )
                return None
            last_called[0] = now
            print(
                f"Rate Limiter Validaton Succeeded: Proceeding with API call for CoinBase..."
            )
            return func(*args, **kwargs)

        return wrapper

    return decorator


# fetch order book from Coinbase and return normalized data
@rate_limit_coinbase(2)  # 2 seconds interval
def fetch_order_book_from_coinbase():
    data = fetch_json(COINBASE_API_URL, dump_json_file=COINBASE_RAW_JSON_DUMP)

    # CoinBase also has quantity column as well in its return values so need to repeat those orders times the quantity mentioned for each to normalize to standard [price, amount] format
    bids = [
        [float(price), float(amount)]
        for price, amount, qty in data.get("bids", [])
        for _ in range(int(qty))
    ]
    asks = [
        [float(price), float(amount)]
        for price, amount, qty in data.get("asks", [])
        for _ in range(int(qty))
    ]

    # Sort bids descending, asks ascending
    bids.sort(key=lambda x: x[0], reverse=True)
    asks.sort(key=lambda x: x[0])

    dump_file = COINBASE_OUTPUT_LIST_DUMP

    if dump_file:
        f = open(dump_file, "w", encoding="utf-8")
        f.write(f"\nTotal bids count: {len(bids)}")
        f.write(f"\nTotal aks count: {len(asks)}")
        f.write("\n\nParsed Bds (sorted descending):\n")
        f.write(json.dumps(bids, indent=2))
        f.write("\n\nParsed Asks (sorted ascending):\n")
        f.write(json.dumps(asks, indent=2))

    return bids, asks


# Rate limiter decorator for Gemini to prevent rapid successive calls
def rate_limit_gemini(min_interval_seconds):
    last_called = [0]  # Independent tracker for Gemini

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            now = time.time()
            if now - last_called[0] < min_interval_seconds:
                print(
                    f"Skipped: Gemini called too recently ({now - last_called[0]:.2f}s ago)"
                )
                return None
            last_called[0] = now
            print(
                "Rate Limiter Validation Succeeded: Proceeding with API call for Gemini..."
            )
            return func(*args, **kwargs)

        return wrapper

    return decorator


# fetch order book from Gemini and return normalized data
@rate_limit_gemini(2)  # 2 seconds interval
def fetch_order_book_from_gemini():
    data = fetch_json(GEMINI_API_URL, dump_json_file=GEMINI_RAW_JSON_DUMP)
    # Here now gemini does not a quantity column in return values so its a direct mapping to [price, amount] format
    bids = [
        [float(entry["price"]), float(entry["amount"])]
        for entry in data.get("bids", [])
        if "price" in entry and "amount" in entry
    ]
    asks = [
        [float(entry["price"]), float(entry["amount"])]
        for entry in data.get("asks", [])
        if "price" in entry and "amount" in entry
    ]

    # Sort bids descending, asks ascending
    bids.sort(key=lambda x: x[0], reverse=True)
    asks.sort(key=lambda x: x[0])

    dump_file = GEMINI_OUTPUT_LIST_DUMP

    if dump_file:
        with open(dump_file, "w", encoding="utf-8") as f:
            f.write(f"\nTotal bids count: {len(bids)}")
            f.write(f"\nTotal aks count: {len(asks)}")
            f.write("\n\nParsed Bids (sorted descending):\n")
            f.write(json.dumps(bids, indent=2))
            f.write("\n\nParsed Asks (sorted ascending):\n")
            f.write(json.dumps(asks, indent=2))

    return bids, asks


# merge order books from exchanges and sort them
def merge_order_books(bids1, asks1, bids2, asks2):
    merged_bids = bids1 + bids2
    merged_asks = asks1 + asks2

    merged_bids.sort(key=lambda x: x[0], reverse=True)
    merged_asks.sort(key=lambda x: x[0])

    dump_file = MERGED_OUTPUT_LIST_DUMP

    if dump_file:
        f = open(dump_file, "w", encoding="utf-8")
        f.write(f"\nTotal bids count: {len(merged_bids)}")
        f.write(f"\nTotal aks count: {len(merged_asks)}")
        f.write("\n\nParsed Bds (sorted descending):\n")
        f.write(json.dumps(merged_bids, indent=2))
        f.write("\n\nParsed Asks (sorted ascending):\n")
        f.write(json.dumps(merged_asks, indent=2))

    return merged_bids, merged_asks


# simulate best sell price for target BTC amount from bids
def best_sell_price(bids, target_btc):
    bids.sort(key=lambda x: x[0], reverse=True)  # Ensure descending order

    total_btc = 0.0
    total_usd = 0.0

    for price, size in bids:
        if total_btc + size <= target_btc:
            total_btc += size
            total_usd += price * size
        else:
            remaining = target_btc - total_btc
            total_btc += remaining
            total_usd += price * remaining
            break

    # LLM /* SK-v.110225-SK LLM */
    if total_btc < target_btc:
        print("Not enough liquidity to fulfill the selling order.")
        return None

    return total_usd


# simulate best buy price for target BTC amount from asks
def best_buy_price(asks, target_btc):
    asks.sort(key=lambda x: x[0])  # Ensure ascending order

    total_btc = 0.0
    total_usd = 0.0

    for price, size in asks:
        if total_btc + size <= target_btc:
            total_btc += size
            total_usd += price * size
        else:
            remaining = target_btc - total_btc
            total_btc += remaining
            total_usd += price * remaining
            break

    if total_btc < target_btc:
        print("Not enough liquidity to fulfill the buying order.")
        return None

    return total_usd


# small unit test to verify rate limiters and call frequency to prevent isssues with exchanges
def test_rate_limits():
    def test_rate_limits_coinbase():
        print("First call coinbase (should succeed):")
        assert fetch_order_book_from_coinbase() is not None

        print("Immediate second call coinbase (should be skipped):")
        assert fetch_order_book_from_coinbase() is None

        print("Waiting 2.1 seconds (coinbase)...")
        time.sleep(2.1)

        print("Third call coinbase (should succeed):")
        assert fetch_order_book_from_coinbase() is not None

    def test_rate_limits_gemini():
        print("First call gemini (should succeed):")
        assert fetch_order_book_from_gemini() is not None

        print("Immediate second call gemini (should be skipped):")
        assert fetch_order_book_from_gemini() is None

        print("Waiting 2.1 seconds (gemini)...")
        time.sleep(2.1)

        print("Third call gemini (should succeed):")
        assert fetch_order_book_from_gemini() is not None

    # Parallel run both above test to ensure no collision
    with ThreadPoolExecutor() as executor:
        executor.submit(test_rate_limits_coinbase)
        executor.submit(test_rate_limits_gemini)


def orderBookAggregator(target_btc):

    MAX_RETRIES = 100  # maximum retries to fetch order books and simulate buy/sell if not enough liquidity
    RETRY_INTERVAL = 0.5  # seconds to wait between retries

    sell_result = None
    buy_result = None

    for attempt in range(
        MAX_RETRIES
    ):  # This main to for core logic to fetch order books and simulate buy/sell and keep retrying if not enough liquidity

        # Fetch Order Books concurrently from exchanges and only proceed when both are done
        print("\nFetching order books from exchanges...")
        print(f"Fetching Attempt No: {attempt + 1} ...")
        with ThreadPoolExecutor() as executor:
            future_cb = executor.submit(fetch_order_book_from_coinbase)
            future_gm = executor.submit(fetch_order_book_from_gemini)

            # Wait for both to finish
            result_cb = future_cb.result()
            result_gm = future_gm.result()

        if result_cb is None or result_gm is None:
            print(
                "One of the exchanges did not return data, retrying again shortly ..."
            )
            time.sleep(RETRY_INTERVAL)
            continue  # skip the rest of the loop and start next attempt

        # Merge order books
        print("Merging order books...")
        merged_orderbook = merge_order_books(
            result_cb[0], result_cb[1], result_gm[0], result_gm[1]
        )  # merge order book

        # Simulate sell
        print("Simulating sell...")
        if sell_result is None:  # only do if not already successful
            sell_result = best_sell_price(merged_orderbook[0], target_btc)

        # Simulate buy
        print("Simulating buy...")
        if buy_result is None:  # only do if not already successful
            buy_result = best_buy_price(merged_orderbook[1], target_btc)

        # Check if both buy are sell are possible with existing merged order book and if so then job is done
        if sell_result and buy_result:
            return (
                buy_result,
                sell_result,
            )  # exit loop if both buy and sell were successful and return both results

        # If we reach here, it means one of the simulations failed due to insufficient liquidity so need to wait for new orders and fetch again
        print("Retrying again with more liquidity...\n")
        time.sleep(RETRY_INTERVAL)  # Optional pacing (not core logic)

    return None  # if we exhaust all retries without success


def main(qty):
    print(f"\nBitCoin Amount to Process: {qty}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Process a quantity input of btc.")
    parser.add_argument(
        "--qty", type=float, required=False, help="Quantity to process", default=10.0
    )  # Default value set to 10 unless specified otherwise
    args = parser.parse_args()
    main(args.qty)

    # test_rate_limits()  # Optional unit test call

    print("\nStarting Main Processing Loop...")
    try:
        result = orderBookAggregator(target_btc=args.qty)
    except requests.exceptions.RequestException as e:
        print(f"An error occurred please the exception message with the support. Error: {e}")
        exit(1)

    if result is None:
        print(
            "\nFailed to simulate buy/sell due to insufficient liquidity after configured retries.\nConsider increasing liquidity by adding more exchange or increasing retries or adjusting quantity."
        )
    else:
        print(f"\nTo buy {args.qty} BTC: ${result[0]:.3f}")
        print(f"To sell {args.qty} BTC: ${result[1]:.3f}\n")
