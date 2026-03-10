from django.contrib import admin
from .models import Rating, Comment, CommentReply, HelpfulVote

admin.site.register(Rating)
admin.site.register(Comment)
admin.site.register(CommentReply)
admin.site.register(HelpfulVote)
