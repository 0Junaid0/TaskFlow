from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication


class TaskFlowJWTAuthentication(JWTAuthentication):
    """JWT authentication that immediately rejects suspended user accounts."""

    def get_user(self, validated_token):
        user = super().get_user(validated_token)
        if getattr(user, "is_suspended", False):
            raise AuthenticationFailed(
                "This account has been suspended. Contact a platform administrator.",
                code="account_suspended",
            )
        return user
