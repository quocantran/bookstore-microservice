from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.shortcuts import get_object_or_404
from django.db.models import Avg, Count
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi

from .models import Review
from .serializers import ReviewSerializer, ReviewSummarySerializer


class ReviewListCreate(APIView):
    """
    GET  /api/reviews/          — list reviews, filter by ?product_id= or ?customer_id=
    POST /api/reviews/          — create or update a review (1 per customer per product)
    """

    @swagger_auto_schema(
        operation_description="List reviews",
        manual_parameters=[
            openapi.Parameter('product_id',  openapi.IN_QUERY, type=openapi.TYPE_INTEGER),
            openapi.Parameter('customer_id', openapi.IN_QUERY, type=openapi.TYPE_INTEGER),
        ],
        responses={200: ReviewSerializer(many=True)}
    )
    def get(self, request):
        qs = Review.objects.all()
        product_id = request.query_params.get('product_id')
        customer_id = request.query_params.get('customer_id')
        if product_id:
            qs = qs.filter(product_id=product_id)
        if customer_id:
            qs = qs.filter(customer_id=customer_id)
        return Response(ReviewSerializer(qs, many=True).data)

    @swagger_auto_schema(
        operation_description="Create or update a review (upsert by product_id + customer_id)",
        request_body=ReviewSerializer,
        responses={200: ReviewSerializer, 201: ReviewSerializer}
    )
    def post(self, request):
        product_id  = request.data.get('product_id')
        customer_id = request.data.get('customer_id')
        if not product_id or not customer_id:
            return Response({'error': 'product_id and customer_id are required'},
                            status=status.HTTP_400_BAD_REQUEST)

        review, created = Review.objects.get_or_create(
            product_id=product_id,
            customer_id=customer_id,
            defaults={
                'customer_name':        request.data.get('customer_name', ''),
                'rating':               request.data.get('rating', 5),
                'title':                request.data.get('title', ''),
                'content':              request.data.get('content', ''),
                'is_verified_purchase': request.data.get('is_verified_purchase', False),
            }
        )

        if not created:
            # Update existing review
            serializer = ReviewSerializer(review, data=request.data, partial=True)
            if serializer.is_valid():
                serializer.save()
                return Response(serializer.data, status=status.HTTP_200_OK)
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        return Response(ReviewSerializer(review).data, status=status.HTTP_201_CREATED)


class ReviewDetail(APIView):
    """GET / PUT / DELETE a single review by PK."""

    def get(self, request, pk):
        review = get_object_or_404(Review, pk=pk)
        return Response(ReviewSerializer(review).data)

    def put(self, request, pk):
        review = get_object_or_404(Review, pk=pk)
        serializer = ReviewSerializer(review, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk):
        review = get_object_or_404(Review, pk=pk)
        review.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class MyReviewView(APIView):
    """
    GET /api/reviews/my/?product_id=X&customer_id=Y
    Returns the review the customer has already written for a product, or 404.
    Used by the frontend to pre-fill the review form.
    """

    def get(self, request):
        product_id  = request.query_params.get('product_id')
        customer_id = request.query_params.get('customer_id')
        if not product_id or not customer_id:
            return Response({'error': 'product_id and customer_id are required'},
                            status=status.HTTP_400_BAD_REQUEST)
        try:
            review = Review.objects.get(product_id=product_id, customer_id=customer_id)
            return Response(ReviewSerializer(review).data)
        except Review.DoesNotExist:
            return Response(None, status=status.HTTP_404_NOT_FOUND)


class ProductReviewSummary(APIView):
    """GET /api/reviews/summary/<product_id>/ — aggregated stats for one product."""

    @swagger_auto_schema(responses={200: ReviewSummarySerializer})
    def get(self, request, product_id):
        qs    = Review.objects.filter(product_id=product_id)
        stats = qs.aggregate(average=Avg('rating'), total=Count('id'))
        dist  = {str(i): qs.filter(rating=i).count() for i in range(1, 6)}
        return Response({
            'product_id':          product_id,
            'average_rating':      round(stats['average'] or 0, 2),
            'total_reviews':       stats['total'],
            'rating_distribution': dist,
        })


class ProductsReviewSummary(APIView):
    """GET /api/reviews/bulk-summary/?product_ids=1,2,3 — stats for multiple products."""

    def get(self, request):
        param = request.query_params.get('product_ids', '')
        if not param:
            return Response({'error': 'product_ids parameter required'},
                            status=status.HTTP_400_BAD_REQUEST)
        try:
            ids = [int(x.strip()) for x in param.split(',')]
        except ValueError:
            return Response({'error': 'Invalid product_ids format'},
                            status=status.HTTP_400_BAD_REQUEST)

        results = []
        for bid in ids:
            qs    = Review.objects.filter(product_id=bid)
            stats = qs.aggregate(average=Avg('rating'), total=Count('id'))
            results.append({
                'product_id':     bid,
                'average_rating': round(stats['average'] or 0, 2),
                'total_reviews':  stats['total'],
            })
        return Response(results)


class CustomerReviewsView(APIView):
    """GET /api/reviews/customer/<customer_id>/ — all reviews by one customer."""

    def get(self, request, customer_id):
        reviews = Review.objects.filter(customer_id=customer_id)
        return Response(ReviewSerializer(reviews, many=True).data)
