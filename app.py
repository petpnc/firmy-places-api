from flask import Flask, request, jsonify, Response
import requests
import csv
from io import StringIO
import os

app = Flask(__name__)

# Google Places API konfigurácia
GOOGLE_API_KEY = os.environ.get('GOOGLE_API_KEY', 'YOUR_API_KEY_HERE')
PLACES_API_URL = "https://maps.googleapis.com/maps/api/place/textsearch/json"
DETAILS_API_URL = "https://maps.googleapis.com/maps/api/place/details/json"

def get_place_details(place_id):
    """
    Získa detailné informácie o mieste vrátane telefónu, webu a emailu
    """
    params = {
        'place_id': place_id,
        'fields': 'name,formatted_address,formatted_phone_number,website,international_phone_number',
        'key': GOOGLE_API_KEY
    }
    
    try:
        response = requests.get(DETAILS_API_URL, params=params, timeout=10)
        data = response.json()
        
        if data.get('status') == 'OK':
            return data.get('result', {})
        return {}
    except Exception as e:
        print(f"Error getting details: {e}")
        return {}

def search_places(query, max_results=20):
    """
    Vyhľadá miesta cez Google Places API
    """
    params = {
        'query': query,
        'key': GOOGLE_API_KEY,
        'language': 'sk'
    }
    
    results = []
    
    try:
        # Prvá stránka výsledkov
        response = requests.get(PLACES_API_URL, params=params, timeout=10)
        data = response.json()
        
        if data.get('status') != 'OK':
            return {'error': f"API Error: {data.get('status')}", 'message': data.get('error_message', '')}
        
        places = data.get('results', [])
        
        # Spracuj každé miesto
        for place in places[:max_results]:
            place_id = place.get('place_id')
            
            # Získaj detailné info
            details = get_place_details(place_id)
            
            place_data = {
                'name': details.get('name', place.get('name', '')),
                'address': details.get('formatted_address', place.get('formatted_address', '')),
                'phone': details.get('formatted_phone_number', details.get('international_phone_number', '')),
                'website': details.get('website', ''),
                'email': '',  # Google Places API neposkytuje email priamo
                'place_id': place_id,
                'rating': place.get('rating', ''),
                'user_ratings_total': place.get('user_ratings_total', '')
            }
            
            results.append(place_data)
        
        return results
        
    except Exception as e:
        return {'error': str(e)}

@app.route('/')
def home():
    return '''
    <!DOCTYPE html>
    <html>
    <head>
        <title>Google Places API Service</title>
        <style>
            body { font-family: Arial; max-width: 800px; margin: 50px auto; padding: 20px; }
            h1 { color: #4285f4; }
            code { background: #f5f5f5; padding: 3px 6px; border-radius: 3px; }
            .example { background: #e8f0fe; padding: 15px; margin: 10px 0; border-radius: 5px; }
            ul { line-height: 1.8; }
        </style>
    </head>
    <body>
        <h1>🗺️ Google Places API Service</h1>
        
        <h2>📌 Použitie:</h2>
        
        <div class="example">
            <strong>JSON formát:</strong><br>
            <code>/api/search?q=restauracie+bratislava&format=json</code>
        </div>
        
        <div class="example">
            <strong>CSV formát:</strong><br>
            <code>/api/search?q=restauracie+bratislava&format=csv</code>
        </div>
        
        <h2>⚙️ Parametre:</h2>
        <ul>
            <li><strong>q</strong> - vyhľadávací dotaz (povinné)<br>
                Príklady: "reštaurácie Bratislava", "autoservisy Trnava", "advokáti Košice"</li>
            <li><strong>format</strong> - json alebo csv (default: json)</li>
            <li><strong>max</strong> - maximálny počet výsledkov 1-20 (default: 20)</li>
        </ul>
        
        <h2>📊 Vracané údaje:</h2>
        <ul>
            <li>Názov firmy</li>
            <li>Adresa</li>
            <li>Telefón</li>
            <li>Web stránka</li>
            <li>Rating a počet hodnotení</li>
            <li>Place ID</li>
        </ul>
        
        <h2>🔑 API Key:</h2>
        <p>Status: <strong style="color: ''' + ('green">NASTAVENÝ' if GOOGLE_API_KEY != 'YOUR_API_KEY_HERE' else 'red">CHÝBA') + '''</strong></p>
        <p>Nastavte environment variable: <code>GOOGLE_API_KEY</code></p>
        
        <h2>💡 Príklady:</h2>
        <div class="example">
            <a href="/api/search?q=pizza+bratislava&max=5" target="_blank">Pizza v Bratislave (5 výsledkov)</a>
        </div>
        <div class="example">
            <a href="/api/search?q=hotel+trnava&format=csv" target="_blank">Hotely v Trnave (CSV)</a>
        </div>
    </body>
    </html>
    '''

@app.route('/api/search')
def search():
    """
    Hlavný endpoint pre vyhľadávanie
    """
    query = request.args.get('q', '')
    format_type = request.args.get('format', 'json').lower()
    max_results = min(int(request.args.get('max', 20)), 20)  # Max 20
    
    # Validácia
    if not query:
        return jsonify({'error': 'Parameter "q" je povinný'}), 400
    
    if GOOGLE_API_KEY == 'YOUR_API_KEY_HERE':
        return jsonify({
            'error': 'API key nie je nastavený',
            'message': 'Nastavte environment variable GOOGLE_API_KEY'
        }), 500
    
    # Vyhľadaj miesta
    results = search_places(query, max_results)
    
    # Kontrola chýb
    if isinstance(results, dict) and 'error' in results:
        return jsonify(results), 500
    
    # CSV formát
    if format_type == 'csv':
        output = StringIO()
        if results:
            fieldnames = ['name', 'address', 'phone', 'website', 'email', 'rating', 'user_ratings_total', 'place_id']
            writer = csv.DictWriter(output, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(results)
        
        return Response(
            output.getvalue(),
            mimetype='text/csv',
            headers={
                'Content-Disposition': f'attachment; filename=places_{query.replace(" ", "_")}.csv'
            }
        )
    
    # JSON formát (default)
    return jsonify({
        'query': query,
        'count': len(results),
        'results': results,
        'api_calls_used': len(results) + 1  # 1 search + N details calls
    })

@app.route('/health')
def health():
    """
    Health check endpoint
    """
    return jsonify({
        'status': 'ok',
        'api_key_set': GOOGLE_API_KEY != 'YOUR_API_KEY_HERE'
    })

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)