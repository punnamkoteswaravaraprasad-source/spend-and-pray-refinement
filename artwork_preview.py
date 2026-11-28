from ui import image_data_uri

def artwork_css():
    artwork = image_data_uri("images/bold-attribution-background-v4.png")
    return f"""
    .stApp.stApp.stApp {{
      background: linear-gradient(rgba(255,248,235,.38), rgba(255,248,235,.52)),
                  url('{artwork}') center top / cover fixed no-repeat #FFF4E8 !important;
    }}
    .stApp.stApp.stApp [data-testid="stAppViewContainer"],
    .stApp.stApp.stApp [data-testid="stMain"] {{
      background: transparent !important;
    }}
    """
