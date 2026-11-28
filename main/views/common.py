from django.shortcuts import (
    render,
    redirect,
    get_object_or_404,
)

from django.http import (
    HttpResponse,
    JsonResponse,
    FileResponse,
    Http404,
)

from django.contrib.auth.decorators import login_required

from django.contrib.auth.models import User

from django.contrib.auth import (
    authenticate,
    login,
    logout,
    update_session_auth_hash,
)

from quiz.models import Quiz, Question, AnswerOption

from django.contrib import messages

from django.conf import settings

from django.utils import timezone

from django.db.models import Avg, Count

import os
import json
import uuid
import random
import requests
import datetime
import base64
import qrcode
from reportlab.pdfgen import canvas
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4

from main.models import *
from quiz.models import *
from main.services.statistics_service import *

from main.permissions import *
from main.services.assignment_service import *
from main.services.question_service import *