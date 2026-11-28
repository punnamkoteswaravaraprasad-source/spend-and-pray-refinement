def artwork_css():
    return f"""
    .stApp.stApp.stApp {{
      background: linear-gradient(rgba(255,248,235,.38), rgba(255,248,235,.52)),
                  url('app/static/storefront-background.png') center top / cover fixed no-repeat #FFF4E8 !important;
    }}
    .stApp.stApp.stApp [data-testid="stAppViewContainer"],
    .stApp.stApp.stApp [data-testid="stMain"] {{
      background: transparent !important;
    }}
    """
