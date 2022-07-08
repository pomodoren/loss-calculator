FROM python:3.9-Alpine

LABEL maintainer="marius.kriegerowski@gfz-potsdam.de"

WORKDIR /usr/src/loss-calculator

# RUN apt-get clean && apt-get -y update && apt-get install -y libgdal-dev sqlite3=3.38 libsqlite3-mod-spatialite
RUN apk update && apk add gdal-dev sqlite libspatialite

# Install dependencies first to improve layer cacheing
COPY setup.py .
RUN pip install --no-cache-dir .

COPY . .
RUN pip install --no-cache-dir .

VOLUME /losscalculator_data
ENV LOSSCALCULATOR_DATA="/losscalculator_data"
ENV SHAKEMAP_HOSTNAME="http://shakemapi:8082"

CMD [ "uvicorn", "--host", "0.0.0.0", "losscalculator.api:app"]
