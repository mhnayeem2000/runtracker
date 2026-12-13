import multiprocessing

bind = "unix:/run/runtracker/gunicorn.sock"
workers = max(2, multiprocessing.cpu_count() * 2 + 1)
threads = 2
timeout = 30
graceful_timeout = 30
max_requests = 2000
max_requests_jitter = 200
accesslog = "-"
errorlog = "-"
