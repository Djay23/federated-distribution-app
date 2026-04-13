# Base Image for faster download and increased security
FROM python:3.12-slim

# Set working directory for future commands
WORKDIR /app

# Get requirements.txt contents & Install the libraries
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt 

# Move code from local root folder into virtual /app folder
COPY . .

# On virtual container, Expose port and intiate startup command (listen to browser requests outside container)
EXPOSE 8000
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]


