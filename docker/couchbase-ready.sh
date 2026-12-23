#!/bin/sh
# Health check of the couchbase service: the first call sets the server up, and it passes once the bucket can be used.
bucket_exists() {
    couchbase-cli bucket-list -c 127.0.0.1 -u probe -p probe-password | grep -q '^default$'
}

bucket_exists && exit 0
couchbase-cli cluster-init -c 127.0.0.1 --cluster-username probe --cluster-password probe-password \
    --services data --cluster-ramsize 256
couchbase-cli bucket-create -c 127.0.0.1 -u probe -p probe-password --bucket default --bucket-type couchbase \
    --bucket-ramsize 128 --bucket-replica 0 --wait
bucket_exists
