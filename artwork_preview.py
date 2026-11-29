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
    /* Use the same cream overlay on the cover, storefront, and owner workspace. */
    .stApp.stApp.stApp:has(.hotvile-landing-marker),
    .stApp.stApp.stApp:has(.storefront-shell),
    .stApp.stApp.stApp:has(.workspace-marker) {{
      background: linear-gradient(rgba(255, 248, 235, .76), rgba(255, 248, 235, .80)),
                  url('app/static/storefront-background.png') center top / cover fixed no-repeat #FFF4E8 !important;
    }}
    /* Dark brand heading remains clear against the lighter artwork. */
    .stApp.stApp.stApp:has(.workspace-marker) .analytics-header h1 {{
      color: #8C2B17 !important;
      text-shadow: 0 1px 2px rgba(255, 255, 255, .45) !important;
      -webkit-text-fill-color: #8C2B17 !important;
    }}
    """
