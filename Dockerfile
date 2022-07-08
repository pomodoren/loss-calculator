FROM python:3.9-alpine

LABEL maintainer="marius.kriegerowski@gfz-potsdam.de"

WORKDIR /usr/src/loss-calculator

# RUN apt-get clean && apt-get -y update && apt-get install -y libgdal-dev sqlite3 libsqlite3-mod-spatialite
# RUN apt-cache policy sqlite3
RUN apk cache clean && apk -y update && apk install -y libgdal-dev sqlite3 libsqlite3-mod-spatialite

# Install dependencies first to improve layer cacheing
COPY setup.py .
RUN pip install --no-cache-dir .

COPY . .
RUN pip install --no-cache-dir .

VOLUME /losscalculator_data
ENV LOSSCALCULATOR_DATA="/losscalculator_data"
ENV SHAKEMAP_HOSTNAME="http://shakemapi:8082"

CMD [ "uvicorn", "--host", "0.0.0.0", "losscalculator.api:app"]
