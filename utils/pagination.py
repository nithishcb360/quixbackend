# # import json
# # from base64 import urlsafe_b64encode

# # from django.core.paginator import Paginator
# # from django.db.models.sql import Query
# # from rest_framework import serializers
# # from rest_framework.response import Response


# # class PaginatedSerializer(serializers.Serializer):
# #     page = serializers.IntegerField(default=1, min_value=1)
# #     limit = serializers.IntegerField(default=100000)


# # class PaginatedResponse(Response):
# #     def __init__(
# #         self,
# #         queryset: Query,
# #         queryset_serializer: serializers.Serializer,
# #         page: int = None,
# #         limit: int = None,
# #         context=None,  # Add a context argument here
# #         *args,
# #         **kwargs
# #     ):
# #         super().__init__(*args, **kwargs)

# #         if page is not None and limit is not None:
# #             paginator = Paginator(queryset, limit)
# #             page_obj = paginator.get_page(page)
# #             result = page_obj.object_list
# #             count = paginator.count
# #         else:
# #             result = queryset
# #             count = len(result)

# #         return Response({
# #             'count': self.page.paginator.count,
# #             'next': self.get_next_link(),
# #             'previous': self.get_previous_link(),
# #             'results': data,
# #         })

# #         response_data = {
# #             "size": len(result),
# #             "data": queryset_serializer(result, many=True, context=context).data,
# #             "count": count,
# #         }

# #         self.data = response_data


# # def get_paginated_response_example(serializer):
# #     fields = [f.lstrip().split(" =")[0] for f in str(serializer()).split("\n")[1:]]
# #     field_dict = dict.fromkeys(fields, "")
# #     return str(
# #         {
# #             "size": 1,
# #             "data": [field_dict],
# #             "count": 1,
# #         }
# #     )


# # # def decode_paginated_next(encoded_next: str, limit: int):
# # #     try:
# # #         data = json.loads(urlsafe_b64decode(encoded_next.encode()).decode())
# # #         next_limit = data.get("limit")

# # #         if limit != next_limit:
# # #             raise InvalidLimit

# # #         return data
# # #     except binascii.Error:
# # #         raise InvalidNextBase64


# # def get_paginated_response(
# #     size: int,
# #     data: list,
# #     limit: int,
# #     next_page_num: int,
# #     has_next_page: bool,
# #     total_results: int = None,
# # ):
# #     response = {
# #         "size": size,
# #         "data": data,
# #     }
# #     if total_results is not None:
# #         response["total_results"] = total_results

# #     if has_next_page:
# #         response["next"] = urlsafe_b64encode(
# #             json.dumps({"limit": limit, "page_num": next_page_num}).encode()
# #         ).decode()

# #     if total_results:
# #         response["total_results"] = total_results

# #     return response
# from rest_framework.pagination import PageNumberPagination
# from .response import APIViewResponseMixin

# class CustomPageNumberPagination(PageNumberPagination):
#     page_size = 10
#     page_size_query_param = 'page_size'
#     max_page_size = 100

#     def get_paginated_response(self, data):
#         return Response({
#             'total': self.page.paginator.count,  # Total number of items
#             'current_page': self.page.number,  # Current page number
#             'total_pages': self.page.paginator.num_pages,  # Total number of pages
#             'results': data
#         })

# from django.db.models.sql import Query
# from rest_framework import serializers

# class PaginatedResponse(APIViewResponseMixin):
#      def __init__(
#         self,
#         queryset: Query,
#         queryset_serializer: serializers.Serializer,
#         page_size: int = None,
#         *args,
#         **kwargs
#     ):

#         paginator = PageNumberPagination()
#         if page_size and page_size == "all":
#             paginator.page_size = queryset.count()
#         elif page_size:
#             paginator.page_size = page_size
#         paginated_queryset = paginator.paginate_queryset(queryset, self.request)
#         serializer = queryset_serializer(
#                 paginated_queryset, many=True, context={"request": self.request}
#             )

#         return Response({
#             'count': self.page.paginator.count,
#             'next': self.get_next_link(),
#             'previous': self.get_previous_link(),
#             'results': data,
#         })
