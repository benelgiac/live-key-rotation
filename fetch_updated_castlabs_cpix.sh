#!/bin/bash

# Get current time in UTC (ISO 8601 format)
start_time=$(date -u +"%Y-%m-%dT%H:%M:%SZ")

# Get time 1 hour from now in UTC (handles macOS vs Linux differences)
if [[ "$OSTYPE" == "darwin"* ]]; then
    end_time=$(date -u -v+1H +"%Y-%m-%dT%H:%M:%SZ")
else
    end_time=$(date -u -d "30 seconds" +"%Y-%m-%dT%H:%M:%SZ")
fi

# Sanitize timestamps for the filename (removes colons, e.g., 2026-04-09T090000Z)
start_filename=$(echo "$start_time" | tr -d ':')
end_filename=$(echo "$end_time" | tr -d ':')

# Define the output filename
output_file="cpix_castlabls_${start_filename}_${end_filename}.cpix"

# Construct the URL
base_url="http://drmtoday-key-rotation-drmtoday-proxy.drmtoday-key-rotation-trunk.svc.k8s.unified-streaming.com/test_1234.cpix"
full_url="${base_url}?start=${start_time}&end=${end_time}"

echo "Fetching URL: $full_url"
echo "Saving response to: $output_file"
echo "----------------------------------------"

# Execute curl and save the output to the file
curl -s "$full_url" -o "$output_file"

echo "Done! File saved successfully."