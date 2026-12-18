from rest_framework import generics, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import BasePermission, AllowAny
from drf_spectacular.utils import extend_schema
from . import services, serializers as s
class Administrator(BasePermission):
    def has_permission(self,request,view):
        user=request.user
        return bool(user and user.is_authenticated and user.is_active and (user.is_superuser or getattr(getattr(user,'profile',None),'role',None)=='ADMIN'))
class Login(APIView):
    permission_classes=[AllowAny]
    authentication_classes=[]
    @extend_schema(request=s.LoginInput,responses={200:s.TokenOutput})
    def post(self,request):
        data=s.LoginInput(data=request.data); data.is_valid(raise_exception=True)
        return Response({'token':services.login(**data.validated_data)})
class Users(generics.ListAPIView):
    permission_classes=[Administrator]
    serializer_class=s.UserOutput
    def get_queryset(self): return services.list_users()
    @extend_schema(request=s.UserInput,responses={201:s.UserOutput})
    def post(self,request):
        data=s.UserInput(data=request.data); data.is_valid(raise_exception=True)
        return Response(s.UserOutput(services.save_user(request.user,dict(data.validated_data))).data,status=201)
class UserDetail(APIView):
    permission_classes=[Administrator]
    @extend_schema(responses=s.UserOutput)
    def get(self,request,pk): return Response(s.UserOutput(services.get_user(pk)).data)
    @extend_schema(request=s.UserInput,responses=s.UserOutput)
    def patch(self,request,pk):
        data=s.UserInput(data=request.data,partial=True); data.is_valid(raise_exception=True)
        return Response(s.UserOutput(services.save_user(request.user,dict(data.validated_data),pk)).data)
class Parameters(APIView):
    permission_classes=[Administrator]
    @extend_schema(responses=s.ParameterSerializer)
    def get(self,request): return Response(s.ParameterSerializer(services.get_parameter()).data)
    @extend_schema(request=s.ParameterSerializer,responses=s.ParameterSerializer)
    def put(self,request):
        data=s.ParameterSerializer(data=request.data); data.is_valid(raise_exception=True)
        return Response(s.ParameterSerializer(services.change_parameter(request.user,**{'minutes':data.validated_data['duration_minutes']})).data)
class Audit(generics.ListAPIView):
    permission_classes=[Administrator]
    serializer_class=s.AuditSerializer
    @extend_schema(parameters=[s.AuditFilter])
    def get(self,*args,**kwargs): return super().get(*args,**kwargs)
    def get_queryset(self):
        data=s.AuditFilter(data=self.request.query_params); data.is_valid(raise_exception=True)
        return services.audit_events(data.validated_data)
