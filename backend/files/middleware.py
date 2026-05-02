"""
Middleware for User ID extraction and Rate Limiting
"""
from django.http import JsonResponse
from django.conf import settings
from .models import ApiRateLimit


class UserIdMiddleware:
    """
    Extract UserId from HTTP header and attach to request.
    """
    def __init__(self, get_response):
        self.get_response = get_response
    
    def __call__(self, request):
        # Extract UserId from header
        user_id = request.headers.get('UserId', request.headers.get('userid', None))
        
        # Attach to request object
        request.user_id = user_id
        
        response = self.get_response(request)
        return response


class RateLimitMiddleware:
    """
    Rate limiting middleware based on UserId.
    Limits API calls to configured number per time period.
    """
    def __init__(self, get_response):
        self.get_response = get_response
        self.rate_limit_calls = getattr(settings, 'RATE_LIMIT_CALLS', 2)
        self.rate_limit_period = getattr(settings, 'RATE_LIMIT_PERIOD_SECONDS', 1)
    
    def __call__(self, request):
        # Only apply rate limiting to API endpoints
        if not request.path.startswith('/api/'):
            return self.get_response(request)
        
        # Get user_id from request (set by UserIdMiddleware)
        user_id = getattr(request, 'user_id', None)
        
        # Require UserId for API requests
        if not user_id:
            return JsonResponse(
                {'error': 'UserId header is required'},
                status=400
            )
        
        # Check rate limit (count existing calls in the window)
        allowed, remaining, retry_after = ApiRateLimit.check_rate_limit(
            user_id,
            limit=self.rate_limit_calls,
            period_seconds=self.rate_limit_period
        )
        
        if not allowed:
            return JsonResponse(
                {
                    'error': 'Call Limit Reached',
                    'details': {
                        'limit': self.rate_limit_calls,
                        'period_seconds': self.rate_limit_period,
                        'retry_after': round(retry_after, 2)
                    }
                },
                status=429
            )
        
        # Record this API call (after check passes)
        ApiRateLimit.record_call(user_id, request.path)
        
        # Process request
        response = self.get_response(request)
        
        # Add rate limit headers
        response['X-RateLimit-Limit'] = str(self.rate_limit_calls)
        response['X-RateLimit-Remaining'] = str(remaining - 1)  # Subtract current call
        response['X-RateLimit-Period'] = str(self.rate_limit_period)
        
        return response

