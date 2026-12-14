import io
import random
import string

from django.contrib.auth import authenticate, login, logout
from django.http import HttpResponse
from django.shortcuts import redirect, render
from PIL import Image, ImageDraw, ImageFont

from .forms import LoginForm

_FONT_PATH = 'C:/Windows/Fonts/arial.ttf'


def _random_code(length=4):
    chars = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
    return ''.join(random.choices(chars, k=length))


def captcha_image(request):
    code = _random_code()
    request.session['captcha_code'] = code.lower()

    width, height = 130, 44
    img = Image.new('RGB', (width, height), (245, 247, 250))
    draw = ImageDraw.Draw(img)

    for _ in range(6):
        color = tuple(random.randint(120, 220) for _ in range(3))
        draw.line(
            (random.randint(0, width), random.randint(0, height),
             random.randint(0, width), random.randint(0, height)),
            fill=color,
            width=1,
        )

    try:
        font = ImageFont.truetype(_FONT_PATH, 30)
    except OSError:
        font = ImageFont.load_default()

    for i, ch in enumerate(code):
        color = tuple(random.randint(20, 120) for _ in range(3))
        draw.text((12 + i * 28, random.randint(3, 9)), ch, fill=color, font=font)

    buf = io.BytesIO()
    img.save(buf, 'PNG')
    return HttpResponse(buf.getvalue(), content_type='image/png')


def login_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard:index')

    if request.method == 'POST':
        form = LoginForm(request.POST)
        if form.is_valid():
            captcha = form.cleaned_data['captcha'].strip().lower()
            if captcha != request.session.get('captcha_code'):
                form.add_error('captcha', '验证码错误')
            else:
                user = authenticate(
                    request,
                    username=form.cleaned_data['username'],
                    password=form.cleaned_data['password'],
                )
                if user is not None and user.is_active:
                    login(request, user)
                    request.session.pop('captcha_code', None)
                    return redirect('dashboard:index')
                form.add_error(None, '用户名或密码错误')
    else:
        form = LoginForm()

    return render(request, 'accounts/login.html', {'form': form})


def logout_view(request):
    logout(request)
    return redirect('accounts:login')
