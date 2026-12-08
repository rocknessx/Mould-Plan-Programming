import pandas as pd
from io import BytesIO

try:
    data = [{"Kod": "Test", "Baz": 1}]
    df = pd.DataFrame(data)
    output = BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False)
    output.seek(0)
    
    df2 = pd.read_excel(output)
    print("Pandas and openpyxl are working correctly.")
    print(df2)
except Exception as e:
    print(f"Error: {e}")
