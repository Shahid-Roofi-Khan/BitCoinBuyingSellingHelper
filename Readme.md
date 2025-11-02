# BitCoin buy and sell helper

### Assumptions

- Latest Python version 3.13.9(lastest as of 2nd Nov 2025) is used and it is assumed that same version will be used to test the solution
- Solution emphasizing on different formats of orders book data from different sources and to normalize them in same standard way so that aggregation processing is straighforward
- We need to enforce using python decorator approach that APIs for different exchanges are not called too often than mentioned threshold
- Solution was created in Windows environment on vscode, it should work on Linux and Mac also not but not tested there.
- If no command line argument is provided default is 10.0 BitCoins

### Usage
```python
Python .\main.py --qty BitCoinAmount
```
e.g:
```powershell
Python ./main.py --qty 1.23213
```
sample execution:
```text
PS E:\Projects\CoinRoutes> Python ./main.py --qty 2
BitCoin Amount to Process: 2.0

Starting Main Processing Loop...


Fetching order books from exchanges...
Fetching Attempt No: 1 ...
Rate Limiter Validaton Succeeded: Proceeding with API call for CoinBase...
Rate Limiter Validation Succeeded: Proceeding with API call for Gemini...
Merging order books...
Simulating sell...
Simulating buy...

To buy 2.0 BTC: $220377.744
To sell 2.0 BTC: $220339.728
```
Note: there is unit test included, to call it just uncomment the function call in main funciton `test_rate_limits()` is called.

sample unit test:
```text
PS E:\Projects\CoinRoutes> Python ./main.py

First call coinbase (should succeed):
Rate Limiter Validaton Succeeded: Proceeding with API call for CoinBase...
First call gemini (should succeed):
Rate Limiter Validation Succeeded: Proceeding with API call for Gemini...
Immediate second call coinbase (should be skipped):
Skipped Coinbase call: called too recently (0.87s ago)
Waiting 2.1 seconds (coinbase)...
Immediate second call gemini (should be skipped):
Skipped: Gemini called too recently (1.17s ago)
Waiting 2.1 seconds (gemini)...
Third call coinbase (should succeed):
Rate Limiter Validaton Succeeded: Proceeding with API call for CoinBase...
Third call gemini (should succeed):
Rate Limiter Validation Succeeded: Proceeding with API call for Gemini...
```
Note: there is sample .rest file also avaiable to checkout the responses of the exchanges in your VSCode JSON viewer

### Dev Notes

To add new exchange simple add api function with the normalization logic and pass the resultant order book into Merge Orders function.

### Author

Shahid Roofi Khan\
shahid.roofi@outlook.com
