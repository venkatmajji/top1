import pandas as pd

def get_spy_tickers():
    url = 'https://en.wikipedia.org/wiki/List_of_S%26P_500_companies'
    tables = pd.read_html(url)
    df = tables[0]  # Table 0 is the S&P 500 constituents
    tickers = df['Symbol'].to_list()
    # Some symbols are written with dots (BRK.B), but for most APIs use '-' (BRK-B)
    tickers = [symbol.replace('.', '-') for symbol in tickers]
    return tickers
