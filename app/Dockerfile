ARG BASE_IMAGE=seleniarm/standalone-chromium
FROM ${BASE_IMAGE}

USER root

RUN apt-get update && \
    apt-get install -y -o Dpkg::Options::="--force-overwrite" \
        python3-venv python3-pip && \
    rm -rf /var/lib/apt/lists/*

RUN mkdir /opt/map-sketcher

COPY requirements.txt /opt/map-sketcher/requirements.txt
RUN python3 -m venv /opt/map-sketcher/venv && \
    /opt/map-sketcher/venv/bin/pip install --no-cache-dir -r /opt/map-sketcher/requirements.txt

COPY main.py map.py /opt/map-sketcher/
COPY startup.sh /opt/map-sketcher/startup.sh
RUN chmod +x /opt/map-sketcher/startup.sh

WORKDIR /opt/map-sketcher

EXPOSE 8000

ENTRYPOINT ["/bin/bash", "/opt/map-sketcher/startup.sh"]
