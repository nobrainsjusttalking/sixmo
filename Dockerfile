# could probably use ubuntu/debian image
FROM python:3.14

# need to install requirements
WORKDIR /app/

COPY requirements.txt .

RUN pip install -r requirements.txt

# should add .venv to dockerignore... maybe just bind it instead?

# playwright install deps i guess, but if im using docker image maybe not?
RUN playwright install-deps
RUN playwright install chromium

CMD ["python", "main.py"]
