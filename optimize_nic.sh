#!/bin/bash
# Скрипт оптимизации NIC для уменьшения потерь UDP пакетов

INTERFACE="enp0s3"  # Измените на ваш интерфейс

echo "=== ОПТИМИЗАЦИЯ СЕТЕВОЙ КАРТЫ ДЛЯ UDP BURST TRAFFIC ==="
echo ""

# Проверка прав root
if [ "$EUID" -ne 0 ]; then
    echo "❌ Требуются права root. Запустите: sudo $0"
    exit 1
fi

echo "Интерфейс: $INTERFACE"
echo ""

# 1. Увеличить RX ring buffer до максимума
echo "1. Увеличение RX ring buffer..."
MAX_RX=$(ethtool -g $INTERFACE | grep -A 4 "Pre-set maximums" | grep "RX:" | awk '{print $2}')
echo "   Максимум: $MAX_RX"
ethtool -G $INTERFACE rx $MAX_RX 2>/dev/null && echo "   ✅ RX buffer установлен: $MAX_RX" || echo "   ⚠ Не удалось изменить"
echo ""

# 2. Увеличить системные буферы приема
echo "2. Увеличение системных буферов..."
sysctl -w net.core.rmem_max=134217728 >/dev/null
sysctl -w net.core.rmem_default=134217728 >/dev/null
sysctl -w net.core.netdev_max_backlog=5000 >/dev/null
echo "   ✅ net.core.rmem_max = 128 MB"
echo "   ✅ net.core.netdev_max_backlog = 5000"
echo ""

# 3. Настроить interrupt coalescing (уменьшить задержку)
echo "3. Настройка interrupt coalescing..."
ethtool -C $INTERFACE rx-usecs 10 rx-frames 16 2>/dev/null && \
    echo "   ✅ rx-usecs=10, rx-frames=16 (быстрая обработка)" || \
    echo "   ⚠ Не поддерживается на этом NIC"
echo ""

# 4. Включить RX flow control
echo "4. Отключение flow control (предотвращает паузы)..."
ethtool -A $INTERFACE rx off tx off 2>/dev/null && \
    echo "   ✅ RX/TX flow control отключен" || \
    echo "   ⚠ Не удалось включить"
echo ""

# 5. Отключить некоторые offload функции (могут мешать)
echo "5. Оптимизация offload features..."
ethtool -K $INTERFACE gro off 2>/dev/null && echo "   ✅ GRO отключен" || echo "   ⚠ GRO не удалось отключить"
ethtool -K $INTERFACE lro off 2>/dev/null && echo "   ✅ LRO отключен" || echo "   ⚠ LRO не удалось отключить"
echo ""

# 6. Увеличить приоритет сетевых прерываний (опционально)
echo "6. Настройка CPU affinity для IRQ (опционально)..."
echo "   ℹ Пропущено. Можно настроить вручную через /proc/irq/*/smp_affinity"
echo ""

echo "=== ТЕКУЩИЕ НАСТРОЙКИ ==="
echo ""
echo "Ring buffer:"
ethtool -g $INTERFACE | grep -A 4 "Current hardware"
echo ""
echo "Системные буферы:"
sysctl net.core.rmem_max net.core.netdev_max_backlog | sed 's/^/  /'
echo ""
echo "Flow control:"
ethtool -a $INTERFACE | grep -E "RX|TX" | sed 's/^/  /'
echo ""

echo "=== ГОТОВО ==="
echo ""
echo "Теперь запустите захват и проверьте потери."
echo "Для постоянного применения добавьте настройки в /etc/sysctl.conf и создайте systemd service."
