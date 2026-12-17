FROM python:3.12-slim

# Informix Client SDK (CSDK) is licensed by IBM/HCL - download it yourself and place
# the extracted SDK in ./csdk (must contain lib/cli/iclit09b.so etc.).
RUN apt-get update && apt-get install -y --no-install-recommends unixodbc unixodbc-dev gcc g++ libncurses6 \
    && rm -rf /var/lib/apt/lists/*

ENV INFORMIXDIR=/opt/IBM/informix
COPY csdk/ ${INFORMIXDIR}/
ENV LD_LIBRARY_PATH=${INFORMIXDIR}/lib:${INFORMIXDIR}/lib/cli:${INFORMIXDIR}/lib/esql \
    PATH=${INFORMIXDIR}/bin:${PATH}

RUN printf "[IBM INFORMIX ODBC DRIVER]\nDriver=%s/lib/cli/iclit09b.so\n" "$INFORMIXDIR" > /etc/odbcinst.ini

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY server.py db.py mock_data.py queries.yaml ./

ENV MCP_TRANSPORT=http
EXPOSE 8000
USER nobody
CMD ["python", "server.py"]
