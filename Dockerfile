FROM debian:bookworm

LABEL maintainer="marius.kriegerowski@gfz-potsdam.de"

WORKDIR /usr/src/loss-calculator

RUN apt-get clean && apt-get -y update && apt-get install -y python3.9 libgdal-dev sqlite3 libsqlite3-mod-spatialite python3-pip
RUN alias python='/usr/bin/python3.9'
RUN alias python3='/usr/bin/python3.9'

# Install dependencies first to improve layer cacheing
COPY setup.py .
RUN python3.9 -m pip install --no-cache-dir .

COPY . .
RUN python3.9 -m  pip install --no-cache-dir .

VOLUME /losscalculator_data
ENV LOSSCALCULATOR_DATA="/losscalculator_data"
ENV SHAKEMAP_HOSTNAME="http://shakemapi:8082"

CMD [ "uvicorn", "--host", "0.0.0.0", "losscalculator.api:app"]
