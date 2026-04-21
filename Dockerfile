FROM python:3.11-slim
ENV PYTHONUNBUFFERED 1

# Update package list and upgrade installed packages
RUN apt-get update && apt-get upgrade -y && \
    apt-get autoremove -y && apt-get clean -y && \
    rm -rf /var/lib/apt/lists/*

# Create a user and set up the working directory
RUN adduser --disabled-password --gecos "" quixapp

WORKDIR /app

RUN mkdir -p /quix_workspace

# Copy application files to the container
COPY . /app
COPY ./requirements.txt /app/requirements.txt
COPY ./start.sh /start.sh
COPY ./entrypoint.sh /entrypoint.sh

# Set appropriate ownership
RUN chown -R quixapp:quixapp /app /start.sh /quix_workspace /entrypoint.sh

# Grant read and write permissions to quixapp user for the quix_workspace directory
RUN chmod -R u+rw /quix_workspace


# Switch to the created user
USER quixapp


# Install the requirements
RUN pip install -r requirements.txt

ENV PATH="/home/quixapp/.local/bin:${PATH}"

# Copy the start script and ensure it's executable
RUN chmod +x /start.sh

# Expose the required port
EXPOSE 8001

# Set the entrypoint to the start script
# ENTRYPOINT ["/start.sh"]

# CMD ["/bin/bash", "-c", "gunicorn --bind 0.0.0.0:8001 --access-logfile - quix_automation_api.wsgi:application"]
# CMD ["/bin/bash", "-c", "/start.sh && gunicorn --bind 0.0.0.0:8001 --access-logfile - quix_automation_api.wsgi:application"]
# CMD ["/bin/bash", "-c", "/start.sh && daphne -u /tmp/daphne.sock quix_automation_api.asgi:application"]
RUN chmod +x /entrypoint.sh
ENTRYPOINT ["/entrypoint.sh"]

