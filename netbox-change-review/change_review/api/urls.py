from netbox.api.routers import NetBoxRouter

from . import views

router = NetBoxRouter()
router.register('review-policies', views.ReviewPolicyViewSet)
router.register('review-policy-rules', views.ReviewPolicyRuleViewSet)
router.register('change-requests', views.ChangeRequestViewSet)
router.register('change-request-reviews', views.ChangeRequestReviewViewSet)

app_name = 'change_review-api'
urlpatterns = router.urls
