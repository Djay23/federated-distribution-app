from django.db import models

# Create your models here.
class Author(models.Model):
    '''
    Docstring for Author
    
    :var TODO: Description
    :var note: Description
    :vartype note: on
    '''
    pass

class Comment(models.Model):
    '''
    TODO: fill in author and entry once andy and oreva are done 
    note: on delete cascade
    '''
    id = models.BigAutoField(primary_key=True)
    author = models.ForeignKey() 
    entry = models.ForeignKey()
    content = models.TextField()
    content_type = models.CharField(max_length=50)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_deleted = models.BooleanField(default=False)

    def __str__(self):
        return f'Comment made by {self.author} on Entry {self.entry_id}'

class Likes(models.Model):
    '''
    TODO: 
    Docstring for Likes
    '''
    pass

class Entry(models.Model):
    '''
    TODO:
    Docstring for Entry
    '''
    pass