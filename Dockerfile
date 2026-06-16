FROM ghcr.io/blooparksystems/bloopark-ci/py3.12-odooe19.0:latest

USER root

COPY ./requirements.txt /tmp/requirements.txt
RUN pip3 install debugpy --break-system-packages \
    && pip3 install -r /tmp/requirements.txt --break-system-packages

ENV PGPASSWORD=odoo
ENV PGUSER=odoo
ENV PGHOST=db

USER odoo
