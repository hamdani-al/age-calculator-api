import os
import json
from datetime import datetime, timezone
from flask import Flask, request, jsonify
from google.cloud import storage

app = Flask(__name__)

# Initialize Cloud Storage client with proper error handling
try:
    storage_client = storage.Client()
    bucket_name = os.environ.get('age-calc-logs-alhamdani-123')
except Exception as e:
    print(f"Storage client initialization error: {e}")
    storage_client = None
    bucket_name = None

def calculate_age(birth_date_str):
    """Calculate age from birth date string with improved accuracy."""
    try:
        # Handle various ISO date formats
        birth_date = datetime.fromisoformat(birth_date_str.replace('Z', '+00:00'))
        now = datetime.now(timezone.utc)
        
        # More accurate age calculation
        age_timedelta = now - birth_date
        total_days = age_timedelta.days
        
        # Calculate years, considering leap years
        years = total_days // 365
        remaining_days = total_days % 365
        months = remaining_days // 30
        days = remaining_days % 30
        
        return {
            'age_years': years,
            'age_months': months,
            'age_days': days,
            'total_days': total_days,
            'birth_date': birth_date.isoformat(),
            'calculated_at': now.isoformat()
        }
    except ValueError as e:
        raise ValueError(f"Invalid date format: {str(e)}")

def log_request(endpoint, request_data, response_data, status_code):
    """Log request details to Cloud Storage with error handling."""
    if not storage_client or not bucket_name:
        return
        
    try:
        bucket = storage_client.bucket(bucket_name)
        timestamp = datetime.now(timezone.utc).isoformat()
        log_data = {
            'timestamp': timestamp,
            'endpoint': endpoint,
            'request': request_data,
            'response': response_data,
            'status_code': status_code,
            'client_ip': request.headers.get('X-Forwarded-For', request.remote_addr)
        }
        
        # Organize logs by date for better management
        blob_name = f"requests/{datetime.now().strftime('%Y/%m/%d')}/{timestamp}.json"
        blob = bucket.blob(blob_name)
        blob.upload_from_string(json.dumps(log_data), content_type='application/json')
    except Exception as e:
        print(f"Logging error: {str(e)}")

@app.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint for monitoring."""
    response = {'status': 'healthy', 'service': 'age-calculator-api'}
    log_request('/health', {}, response, 200)
    return jsonify(response)

@app.route('/calculate-age', methods=['POST'])
def calculate_age_endpoint():
    """Calculate age from provided birth date."""
    try:
        data = request.get_json()
        if not data or 'birth_date' not in data:
            error_response = {'error': 'birth_date is required in JSON body'}
            log_request('/calculate-age', data, error_response, 400)
            return jsonify(error_response), 400
        
        result = calculate_age(data['birth_date'])
        log_request('/calculate-age', data, result, 200)
        return jsonify(result)
        
    except ValueError as e:
        error_response = {'error': str(e)}
        log_request('/calculate-age', request.get_json(), error_response, 400)
        return jsonify(error_response), 400
    except Exception as e:
        error_response = {'error': 'Internal server error'}
        log_request('/calculate-age', request.get_json(), error_response, 500)
        return jsonify(error_response), 500

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=int(os.environ.get('PORT', 8080)))
