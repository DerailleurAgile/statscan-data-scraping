import requests

response = requests.get("https://ised-isde.canada.ca/site/office-superintendent-bankruptcy/en/insolvency-and-ccaa-statistics-canada")
with open('page.html', 'w', encoding='utf-8') as f:
    f.write(response.text)
