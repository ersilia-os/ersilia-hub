# Python3 #

The [integration/basic_client.py](integration/basic_client.py) gives a simple example of Python integration with the Ersilia Hub API.

The integration logs in with an Ersilia Hub account to submit a job, wait for the result and print to a CSV file.
Set your account credentials as environment variables before running it:

```
export ERSILIA_HUB_USERNAME=<username>
export ERSILIA_HUB_PASSWORD=<password>
python basic_client.py eos2m0f ../examples/smiles_100.csv smiles_100_output.csv
```

User sessions expire after 5 minutes, so the client refreshes its session every 2 minutes while it waits for a result.

## To get active models from server ##

```
python basic_client.py print_models
```