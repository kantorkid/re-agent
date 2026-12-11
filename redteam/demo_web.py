from src import tools, web

tools.is_data_fresh = lambda *args, **kwargs: True
print("DEMO MODE: mock listings, freshness faked in memory. Open http://127.0.0.1:8000")
web.main()
