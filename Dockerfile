FROM python:3

WORKDIR /usr/src/loss-calculator

RUN apt-get clean && apt-get -y update && apt-get install -y libgdal-dev

COPY . .
RUN pip3 install --no-cache-dir .

ENV LOSSCALCULATOR_DATA="examples/example_cell/data"
ENV SHAKEMAP_HOSTNAME="http://shakemapi"

CMD [ "uvicorn", "losscalculator.api:app"]
