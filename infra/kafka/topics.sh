#!/bin/bash
# Create all NEXUS Kafka topics
# Run once after Kafka cluster starts

KAFKA_BIN="${KAFKA_BIN:-/usr/bin}"
BOOTSTRAP="${KAFKA_BOOTSTRAP_SERVERS:-localhost:9092}"

create_topic() {
  local topic=$1
  local partitions=${2:-6}
  local retention_ms=${3:-604800000}   # 7 days default

  "$KAFKA_BIN/kafka-topics.sh" --create \
    --bootstrap-server "$BOOTSTRAP" \
    --topic "$topic" \
    --partitions "$partitions" \
    --replication-factor 1 \
    --config "retention.ms=$retention_ms" \
    --if-not-exists

  echo "  Created: $topic (partitions=$partitions, retention=${retention_ms}ms)"
}

echo "=== Creating NEXUS Kafka topics ==="

echo "--- Brazil ---"
create_topic "nexus.br.receita_federal"       6
create_topic "nexus.br.cnj_datajud"           12 604800000
create_topic "nexus.br.bcb_macro"             3
create_topic "nexus.br.cvm_fidc"              6
create_topic "nexus.br.serasa"                6
create_topic "nexus.br.reclame_aqui"          3
create_topic "nexus.br.b3_market"             6

echo "--- US ---"
create_topic "nexus.us.sec_edgar"             6
create_topic "nexus.us.sec_8k_alerts"         6 2592000000
create_topic "nexus.us.pacer"                 6
create_topic "nexus.us.fred_macro"            3
create_topic "nexus.us.experian_us"           6
create_topic "nexus.us.gdelt_news"            12 604800000

echo "--- Internal ---"
create_topic "nexus.internal.entity_resolved" 6
create_topic "nexus.internal.graph_update"    6
create_topic "nexus.internal.feature_ready"   6
create_topic "nexus.internal.early_warning"   12 2592000000

echo "=== All topics created ==="
