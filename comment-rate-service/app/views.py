from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.shortcuts import get_object_or_404
from django.db.models import Avg, Count
from django.conf import settings
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
import requests

from .models import Rating, Comment, CommentReply, HelpfulVote
from .serializers import (
    RatingSerializer,
    CommentSerializer,
    CommentReplySerializer,
    CreateReviewSerializer,
    BookRatingSummarySerializer,
    HelpfulVoteSerializer
)


class RatingListCreate(APIView):
    """List all ratings or create a new one"""
    
    @swagger_auto_schema(
        operation_description="List all ratings",
        manual_parameters=[
            openapi.Parameter('book_id', openapi.IN_QUERY, type=openapi.TYPE_INTEGER),
            openapi.Parameter('customer_id', openapi.IN_QUERY, type=openapi.TYPE_INTEGER),
        ],
        responses={200: RatingSerializer(many=True)}
    )
    def get(self, request):
        ratings = Rating.objects.all()
        
        book_id = request.query_params.get('book_id')
        if book_id:
            ratings = ratings.filter(book_id=book_id)
        
        customer_id = request.query_params.get('customer_id')
        if customer_id:
            ratings = ratings.filter(customer_id=customer_id)
        
        serializer = RatingSerializer(ratings, many=True)
        return Response(serializer.data)

    @swagger_auto_schema(
        operation_description="Create or update a rating",
        request_body=RatingSerializer,
        responses={201: RatingSerializer}
    )
    def post(self, request):
        book_id = request.data.get('book_id')
        customer_id = request.data.get('customer_id')
        
        # Update existing rating if exists
        try:
            existing = Rating.objects.get(book_id=book_id, customer_id=customer_id)
            serializer = RatingSerializer(existing, data=request.data, partial=True)
            if serializer.is_valid():
                serializer.save()
                return Response(serializer.data)
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        except Rating.DoesNotExist:
            pass
        
        serializer = RatingSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class RatingDetail(APIView):
    """Retrieve, update or delete a rating"""
    
    def get(self, request, pk):
        rating = get_object_or_404(Rating, pk=pk)
        serializer = RatingSerializer(rating)
        return Response(serializer.data)

    def put(self, request, pk):
        rating = get_object_or_404(Rating, pk=pk)
        serializer = RatingSerializer(rating, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk):
        rating = get_object_or_404(Rating, pk=pk)
        rating.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class CommentListCreate(APIView):
    """List all comments or create a new one"""
    
    @swagger_auto_schema(
        operation_description="List all comments",
        manual_parameters=[
            openapi.Parameter('book_id', openapi.IN_QUERY, type=openapi.TYPE_INTEGER),
            openapi.Parameter('customer_id', openapi.IN_QUERY, type=openapi.TYPE_INTEGER),
        ],
        responses={200: CommentSerializer(many=True)}
    )
    def get(self, request):
        comments = Comment.objects.filter(is_approved=True)
        
        book_id = request.query_params.get('book_id')
        if book_id:
            comments = comments.filter(book_id=book_id)
        
        customer_id = request.query_params.get('customer_id')
        if customer_id:
            comments = comments.filter(customer_id=customer_id)
        
        serializer = CommentSerializer(comments, many=True)
        return Response(serializer.data)

    @swagger_auto_schema(
        operation_description="Create a new comment",
        request_body=CommentSerializer,
        responses={201: CommentSerializer}
    )
    def post(self, request):
        serializer = CommentSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class CommentDetail(APIView):
    """Retrieve, update or delete a comment"""
    
    def get(self, request, pk):
        comment = get_object_or_404(Comment, pk=pk)
        serializer = CommentSerializer(comment)
        return Response(serializer.data)

    def put(self, request, pk):
        comment = get_object_or_404(Comment, pk=pk)
        serializer = CommentSerializer(comment, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk):
        comment = get_object_or_404(Comment, pk=pk)
        comment.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class CreateReview(APIView):
    """Create a combined rating and comment (review)"""
    
    @swagger_auto_schema(
        operation_description="Create a book review (rating + optional comment)",
        request_body=CreateReviewSerializer,
        responses={201: 'Review created successfully'}
    )
    def post(self, request):
        serializer = CreateReviewSerializer(data=request.data)
        if serializer.is_valid():
            data = serializer.validated_data
            
            # Create or update rating
            rating, _ = Rating.objects.update_or_create(
                book_id=data['book_id'],
                customer_id=data['customer_id'],
                defaults={'rating': data['rating']}
            )
            
            # Create comment if content provided
            comment = None
            if data.get('content'):
                comment = Comment.objects.create(
                    book_id=data['book_id'],
                    customer_id=data['customer_id'],
                    customer_name=data.get('customer_name', ''),
                    title=data.get('title', ''),
                    content=data['content']
                )
            
            return Response({
                'message': 'Review created successfully',
                'rating': RatingSerializer(rating).data,
                'comment': CommentSerializer(comment).data if comment else None
            }, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class BookRatingSummary(APIView):
    """Get rating summary for a book"""
    
    @swagger_auto_schema(
        operation_description="Get rating summary for a book",
        responses={200: BookRatingSummarySerializer}
    )
    def get(self, request, book_id):
        ratings = Rating.objects.filter(book_id=book_id)
        
        # Calculate statistics
        stats = ratings.aggregate(
            average=Avg('rating'),
            total=Count('id')
        )
        
        # Calculate distribution
        distribution = {}
        for i in range(1, 6):
            distribution[str(i)] = ratings.filter(rating=i).count()
        
        # Count comments
        total_comments = Comment.objects.filter(book_id=book_id, is_approved=True).count()
        
        return Response({
            'book_id': book_id,
            'average_rating': round(stats['average'] or 0, 2),
            'total_ratings': stats['total'],
            'rating_distribution': distribution,
            'total_comments': total_comments
        })


class BooksRatingSummary(APIView):
    """Get rating summary for multiple books"""
    
    @swagger_auto_schema(
        operation_description="Get rating summary for multiple books",
        manual_parameters=[
            openapi.Parameter('book_ids', openapi.IN_QUERY, 
                            description="Comma-separated book IDs", 
                            type=openapi.TYPE_STRING),
        ],
        responses={200: 'List of book rating summaries'}
    )
    def get(self, request):
        book_ids_param = request.query_params.get('book_ids', '')
        if not book_ids_param:
            return Response({'error': 'book_ids parameter required'}, 
                          status=status.HTTP_400_BAD_REQUEST)
        
        try:
            book_ids = [int(x.strip()) for x in book_ids_param.split(',')]
        except ValueError:
            return Response({'error': 'Invalid book_ids format'}, 
                          status=status.HTTP_400_BAD_REQUEST)
        
        results = []
        for book_id in book_ids:
            ratings = Rating.objects.filter(book_id=book_id)
            stats = ratings.aggregate(average=Avg('rating'), total=Count('id'))
            results.append({
                'book_id': book_id,
                'average_rating': round(stats['average'] or 0, 2),
                'total_ratings': stats['total']
            })
        
        return Response(results)


class BookComments(APIView):
    """Get all comments for a book"""
    
    @swagger_auto_schema(
        operation_description="Get all comments for a book",
        responses={200: CommentSerializer(many=True)}
    )
    def get(self, request, book_id):
        comments = Comment.objects.filter(book_id=book_id, is_approved=True)
        serializer = CommentSerializer(comments, many=True)
        return Response(serializer.data)


class CustomerReviews(APIView):
    """Get all reviews by a customer"""
    
    @swagger_auto_schema(
        operation_description="Get all reviews by a customer",
        responses={200: CommentSerializer(many=True)}
    )
    def get(self, request, customer_id):
        comments = Comment.objects.filter(customer_id=customer_id)
        ratings = Rating.objects.filter(customer_id=customer_id)
        
        return Response({
            'comments': CommentSerializer(comments, many=True).data,
            'ratings': RatingSerializer(ratings, many=True).data
        })


class CommentReplyCreate(APIView):
    """Add a reply to a comment"""
    
    @swagger_auto_schema(
        operation_description="Add a reply to a comment",
        request_body=CommentReplySerializer,
        responses={201: CommentReplySerializer}
    )
    def post(self, request, comment_id):
        comment = get_object_or_404(Comment, pk=comment_id)
        serializer = CommentReplySerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(comment=comment)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class VoteHelpful(APIView):
    """Mark a comment as helpful"""
    
    @swagger_auto_schema(
        operation_description="Vote a comment as helpful/not helpful",
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'customer_id': openapi.Schema(type=openapi.TYPE_INTEGER),
                'is_helpful': openapi.Schema(type=openapi.TYPE_BOOLEAN),
            }
        ),
        responses={200: 'Vote recorded'}
    )
    def post(self, request, comment_id):
        comment = get_object_or_404(Comment, pk=comment_id)
        customer_id = request.data.get('customer_id')
        is_helpful = request.data.get('is_helpful', True)
        
        if not customer_id:
            return Response({'error': 'customer_id required'}, 
                          status=status.HTTP_400_BAD_REQUEST)
        
        vote, created = HelpfulVote.objects.update_or_create(
            comment=comment,
            customer_id=customer_id,
            defaults={'is_helpful': is_helpful}
        )
        
        # Update helpful count
        comment.helpful_count = HelpfulVote.objects.filter(
            comment=comment, is_helpful=True
        ).count()
        comment.save()
        
        return Response({
            'message': 'Vote recorded',
            'helpful_count': comment.helpful_count
        })
