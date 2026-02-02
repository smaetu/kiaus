#!/bin/bash
# Скрипт диагностики NIC для определения причины потерь пакетов

INTERFACE="enp0s3"  # Измените на ваш интерфейс

echo "=== ДИАГНОСТИКА СЕТЕВОЙ КАРТЫ ==="
echo ""

# 1. Текущие параметры NIC
echo "1. Параметры соединения:"
ethtool $INTERFACE | grep -E "Speed|Duplex|Link detected|Auto-negotiation"
echo ""

# 2. Ring buffer размеры
echo "2. Ring buffer:"
ethtool -g $INTERFACE
echo ""

# 3. Interrupt coalescing
echo "3. Interrupt coalescing (задержки обработки):"
ethtool -c $INTERFACE 2>/dev/null || echo "Не поддерживается"
echo ""

# 4. Flow control
echo "4. Flow control:"
ethtool -a $INTERFACE
echo ""

# 5. Offload features
echo "5. Offload features (могут влиять на производительность):"
ethtool -k $INTERFACE | grep -E "rx-checksumming|tx-checksumming|scatter-gather|tcp-segmentation|generic-receive-offload|generic-segmentation-offload"
echo ""

# 6. Текущая статистика ошибок
echo "6. Статистика ошибок NIC:"
ethtool -S $INTERFACE | grep -E "rx_packets|rx_errors|rx_dropped|rx_missed|rx_no_buffer|rx_over|alloc.*fail"
echo ""

# 7. Системные сетевые буферы
echo "7. Системные буферы:"
sysctl net.core.rmem_max net.core.rmem_default net.core.netdev_max_backlog
echo ""

# 8. Информация о драйвере
echo "8. Драйвер NIC:"
ethtool -i $INTERFACE
echo ""

echo "=== РЕКОМЕНДАЦИИ ==="
echo ""
echo "Запустите захват и сравните статистику ДО и ПОСЛЕ:"
echo "  ethtool -S $INTERFACE > before.txt"
echo "  # ... запустить захват ..."
echo "  ethtool -S $INTERFACE > after.txt"
echo "  diff before.txt after.txt"
