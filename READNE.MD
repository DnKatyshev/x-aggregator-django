mkdir ./var
mkdir ./var/logs
mkdir ./var/logs/celery
chmod 777 ./var
chmod 777 ./var/logs
chmod 777 ./var/logs/celery
sudo docker compose --env-file important/.env up --build -d
