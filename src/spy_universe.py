import pandas as pd
import urllib.request

def get_spy_tickers():
    url = 'https://en.wikipedia.org/wiki/List_of_S%26P_500_companies'

    # Create a request with a User-Agent header to mimic a browser
    req = urllib.request.Request(
        url, 
        headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko)\
             Chrome/58.0.3029.110 Safari/537.3'}
    )

    # Open the URL and read HTML content
    with urllib.request.urlopen(req) as response:
        html = response.read()

    # Use pandas to read tables from the HTML content
    tables = pd.read_html(html)
    df = tables[0]
    tickers = df['Symbol'].to_list()
    tickers = [symbol.replace('.', '-') for symbol in tickers]  # fix special chars

    return tickers
