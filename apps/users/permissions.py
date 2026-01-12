from rest_framework import permissions

class IsAdminUser(permissions.BasePermission):
    """
    Custom permission to only allow admin users.
    """
    
    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated and request.user.is_admin

class IsManagerOrAdmin(permissions.BasePermission):
    """
    Custom permission to only allow manager or admin users.
    """
    
    def has_permission(self, request, view):
        return (
            request.user and 
            request.user.is_authenticated and 
            (request.user.is_manager or request.user.is_admin)
        )

class IsOwnerOrReadOnly(permissions.BasePermission):
    """
    Custom permission to only allow owners of an object to edit it.
    """
    
    def has_object_permission(self, request, view, obj):
        # Read permissions are allowed to any authenticated request
        if request.method in permissions.SAFE_METHODS:
            return True
        
        # Write permissions are only allowed to the owner or admin
        return obj == request.user or request.user.is_admin

class CanManageUser(permissions.BasePermission):
    """
    Custom permission to check if user can manage another user.
    """
    
    def has_object_permission(self, request, view, obj):
        # Admin can manage anyone
        if request.user.is_admin:
            return True
        
        # Manager can only manage employees
        if request.user.is_manager and obj.is_employee:
            return True
        
        # Users can manage themselves
        if obj == request.user:
            return True
        
        return False

class CanViewReports(permissions.BasePermission):
    """
    Custom permission to check if user can view reports.
    """
    
    def has_permission(self, request, view):
        return (
            request.user and 
            request.user.is_authenticated and 
            request.user.can_view_reports()
        )

class IsEmployee(permissions.BasePermission):
    """
    Custom permission to only allow employee users.
    """
    
    def has_permission(self, request, view):
        return (
            request.user and 
            request.user.is_authenticated and 
            request.user.is_employee
        )
