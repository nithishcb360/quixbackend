from django_otp import devices_for_user
from django_otp.plugins.otp_static.models import StaticDevice, StaticToken


def get_user_static_device(user, confirmed=False):
    # devices = devices_for_user(user, confirmed=confirmed)
    # print(devices)
    # for device in devices:
    #     if isinstance(device, StaticDevice):
    #         return device
    device = StaticDevice.objects.filter(user=user).first()
    return device


def create_user_static_device(user):
    device = get_user_static_device(user)
    number_of_static_tokens = 6
    tokens = []
    if not device:
        device = StaticDevice.objects.create(user=user, name="Static")
        device.token_set.all().delete()
        for n in range(number_of_static_tokens):
            token = StaticToken.random_token()
            device.token_set.create(token=token)
            # tokens.append(token.decode('utf-8'))
            if isinstance(token, bytes):
                tokens.append(token.decode("utf-8"))
            else:
                tokens.append(token)
    return tokens
