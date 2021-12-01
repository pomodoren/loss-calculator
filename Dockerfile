FROM python:3

WORKDIR /usr/src/loss-calculator

RUN apt-get clean && apt-get -y update && apt-get install -y libgdal-dev

COPY setup.py .
RUN pip3 install --no-cache-dir .

COPY . .
RUN pip3 install --no-cache-dir .

VOLUME /losscalculator_data
ENV LOSSCALCULATOR_DATA="/losscalculator_data"
ENV SHAKEMAP_HOSTNAME="http://shakemapi:8080"

CMD [ "uvicorn", "--host", "0.0.0.0", "losscalculator.api:app"]
