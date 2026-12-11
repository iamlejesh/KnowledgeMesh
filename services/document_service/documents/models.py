from django.db import models


class Document(models.Model):

    STATUS_CHOICES = [
        ('uploaded', 'Uploaded'),
        ('processing', 'Processing'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
    ]

    tenant_id = models.PositiveBigIntegerField()
    uploaded_by_id = models.PositiveBigIntegerField()

    title = models.CharField(max_length=255)
    file = models.FileField(upload_to='documents/')

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='uploaded'
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.title