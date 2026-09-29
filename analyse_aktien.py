import pandas as pd
import yfinance as yf
from datetime import datetime, timedelta

JAHRE = 3
CSV_DATEIPFAD = "/Users/pascalfischer/Documents/Pascal Daten/Asset Management/PyCharm_Projects/tickers.csv"


def lade_tickers(pfad):
    df = pd.read_csv(pfad)
    if 'Ticker' not in df.columns:
        raise ValueError("CSV-Datei benötigt eine Spalte 'Ticker'")
    return df['Ticker'].dropna().unique().tolist()


def analysiere_ticker(ticker):
    try:
        stock = yf.Ticker(ticker)

        # Kursdaten (3 Jahre)
        end = datetime.today()
        start = end - timedelta(days=365 * JAHRE)
        hist = stock.history(start=start, end=end)

        if hist.empty or len(hist) < 2:
            print(f"Keine Kursdaten für {ticker}")
            return None

        start_price = hist['Close'].iloc[0]
        end_price = hist['Close'].iloc[-1]
        annual_return = ((end_price / start_price) ** (1 / JAHRE)) - 1

        # Finanzdaten
        fin_data = stock.financials
        cf_data = stock.cashflow
        bs_data = stock.balance_sheet
        info = stock.info

        # Umsatzwachstum
        try:
            revenues = fin_data.loc['Total Revenue'].dropna()
            if len(revenues) >= 3:
                growth = [(revenues.iloc[i] / revenues.iloc[i+1]) - 1 for i in range(2)]
                avg_rev_growth = sum(growth) / len(growth)
            else:
                avg_rev_growth = None
        except:
            avg_rev_growth = None

        # Pre Tax Income growth
        try:
            pretax_rev = fin_data.loc['Pretax Income'].dropna()
            if len(pretax_rev) >= 3:
                growth = [(pretax_rev.iloc[i] / pretax_rev.iloc[i + 1]) - 1 for i in range(2)]
                avg_pretax_rev = sum(growth) / len(growth)
            else:
                avg_pretax_rev = None
        except:
            avg_pretax_rev = None

        # Nettoverschuldung / Free Cash Flow
        try:
            total_debt = bs_data.loc['Total Debt'].iloc[0] if 'Total Debt' in bs_data.index else 0
            liquid_assets = bs_data.loc['Cash And Cash Equivalents'].iloc[0] if 'Cash And Cash Equivalents' in bs_data.index else 0
            net_debt = total_debt - liquid_assets

            fcf = cf_data.loc['Free Cash Flow'].iloc[0] if 'Free Cash Flow' in cf_data.index else 0
            net_debt_to_fcf = net_debt / fcf if fcf != 0 else None
        except:
            net_debt_to_fcf = None

        # ROIC
        try:
            invested_capital = bs_data.loc['Invested Capital'].iloc[0] if 'Invested Capital' in bs_data.index else 0
            pretax_income = fin_data.loc['Pretax Income'].iloc[0] if 'Pretax Income' in fin_data.index else 0
            roic = pretax_income / invested_capital
        except:
            roic = None

        # Operating Margin
        try:
            operating_revenues = fin_data.loc['Operating Revenue'].iloc[0] if 'Operating Revenue' in fin_data.index else 0
            pretax_income = fin_data.loc['Pretax Income'].iloc[0] if 'Pretax Income' in fin_data.index else 0
            operating_margin = pretax_income / operating_revenues
        except:
            operating_margin = None

        # EV vs. Pretax Income
        try:
            enterprise_value = info.get('enterpriseValue', None)
            pretax_income = fin_data.loc['Pretax Income'].iloc[0] if 'Pretax Income' in fin_data.index else 0
            ev_income = enterprise_value / pretax_income
        except:
            ev_income = None

        # PEG Ratio
        try:
            pe_ratio = info.get('forwardPE', None)
            earning_growth = info.get('earningsGrowth', None)

            if pe_ratio is not None and earning_growth is not None and earning_growth != 0:
                berechnetes_peg = pe_ratio / (earning_growth * 100)
                peg_ratio = berechnetes_peg if berechnetes_peg >= 0 else None
            else:
                peg_ratio = None
        except:
            peg_ratio = None

        # EPS & Dividendenrendite & PE, PEG and Stock Data
        eps_ttm = info.get('trailingEps', None)
        dividend_yield = info.get('dividendYield', None)
        forward_pe = info.get('forwardPE', None)
        fifty_high = info.get('fiftyTwoWeekHigh', None)
        fifty_low = info.get('fiftyTwoWeekLow', None)
        current = info.get('currentPrice', None)
        two_hundred_avg = info.get('twoHundredDayAverage', None)
        sector = info.get('sector', None)
        company_name = info.get('shortName', None)
        country = info.get('country', None)

        return {
            'Ticker': ticker,
            'Name': company_name,
            'Country': country,
            'Frwd PE': round(forward_pe, 2) if forward_pe is not None else None,
            'PEG Ratio': round(peg_ratio, 2) if peg_ratio is not None else None,
            '52 week high': round(fifty_high, 2) if fifty_high is not None else None,
            '52 week low': round(fifty_low, 2) if fifty_low is not None else None,
            '200 Day Moving avg': round(two_hundred_avg, 2) if two_hundred_avg is not None else None,
            'Current Price': round(current, 2) if current is not None else None,
            'Ø Rendite (3J) %': round(annual_return * 100, 2),
            'Ø Umsatzwachstum (3J) %': round(avg_rev_growth * 100, 2) if avg_rev_growth is not None else None,
            'Ø Pretax Income Wachstum (3J) %': round(avg_pretax_rev * 100, 2) if avg_pretax_rev is not None else None,
            'Operating Margin vs. Pretax Income %': round(operating_margin * 100, 2) if operating_margin is not None else None,
            'NetDebt/FCF (FY last reported / (in yrs)': round(net_debt_to_fcf, 2) if net_debt_to_fcf is not None else None,
            'Return Invested Capital vs. Pretax Income': round(roic * 100, 2) if roic is not None else None,
            'Enterprise Value vs. Pretax Income': round(ev_income, 2) if ev_income is not None else None,
            'EPS (TTM)': round(eps_ttm, 2) if eps_ttm is not None else None,
            'Forward trailing Dividend Yield [%]': round(dividend_yield, 2) if dividend_yield is not None else None,
            'Industry-Sector': sector if sector is not None else None
        }

    except Exception as e:
        print(f"Fehler bei {ticker}: {e}")
        return None


def main():
    try:
        tickers = lade_tickers(CSV_DATEIPFAD)
    except Exception as e:
        print(f"Fehler beim Laden der Tickers: {e}")
        return

    daten = []
    print(f"Analysiere {len(tickers)} Ticker...\n")

    for ticker in tickers:
        print(f"Analysiere {ticker}...")
        result = analysiere_ticker(ticker)
        if result:
            daten.append(result)

    df = pd.DataFrame(daten)
    print("\nErgebnisse:\n")
    print(df)

    # Save to main location
    output_datei = "/Users/pascalfischer/Documents/Pascal Daten/Asset Management/PyCharm_Projects/analyse_ergebnisse.csv"
    df.to_csv(output_datei, index=False)
    print(f"\nDaten gespeichert in '{output_datei}'.")

    # Auto-archive with today's date (for Supabase upload)
    date_str = datetime.today().strftime("%d%m%y")
    archive_datei = f"/Users/pascalfischer/Documents/Pascal Daten/Asset Management/PyCharm_Projects/Archive_Data/analyse_ergebnisse_{date_str}.csv"
    df.to_csv(archive_datei, index=False)
    print(f"Archiviert als '{archive_datei}'.")


if __name__ == "__main__":
    main()
