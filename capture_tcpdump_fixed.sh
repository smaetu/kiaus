#!/bin/bash
# Захват tcpdump С правильным фильтром (все фрагменты)

echo "╔════════════════════════════════════════════════════════════╗"
echo "║   TCPDUMP ЗАХВАТ (исправленный - ВСЕ фрагменты!)          ║"
echo "╚════════════════════════════════════════════════════════════╝"
echo ""

# Проверка root
if [ "$EUID" -ne 0 ]; then
    echo "❌ Требуются права root!"
    echo "   Запустите: sudo ./capture_tcpdump_fixed.sh"
    exit 1
fi

# Определение интерфейса
IFACE=$(ip addr show | grep "inet 194.1.1" | head -1 | awk '{print $NF}')

if [ -z "$IFACE" ]; then
    IFACE="enp0s3"
    echo "⚠️  Автоопределение не удалось, используется: $IFACE"
else
    echo "✓ Найден интерфейс: $IFACE"
fi

echo ""
echo "🎯 Настройки:"
echo "   Интерфейс: $IFACE"
echo "   IP источники: 194.1.1.101, 194.1.1.102"
echo "   Порты: 30001, 30002"
echo "   Метод: tcpdump с фильтром по IP (ВСЕ фрагменты!)"
echo ""
echo "📝 Фильтр:"
echo "   'src host 194.1.1.101 or src host 194.1.1.102'"
echo "   Этот фильтр захватывает ВСЕ IP пакеты от источников,"
echo "   включая все фрагменты!"
echo ""
read -p "Нажмите Enter для начала или Ctrl+C для отмены..."

echo ""
echo "▶️  ЗАХВАТ ЗАПУЩЕН"
echo "════════════════════════════════════════════════════════════"
echo "Отправьте данные с устройства, затем нажмите Ctrl+C"
echo ""

# Удаляем старый PCAP
rm -f capture_fixed.pcap

# ПРАВИЛЬНЫЙ фильтр - по IP источнику!
nice -n -20 tcpdump -i "$IFACE" -s 0 -w capture_fixed.pcap -B 2000000 \
  "src host 194.1.1.101 or src host 194.1.1.102"

echo ""
echo "════════════════════════════════════════════════════════════"
echo "✓ Захват завершён!"
echo ""

# Статистика PCAP
if [ -f "capture_fixed.pcap" ]; then
    SIZE=$(ls -lh capture_fixed.pcap | awk '{print $5}')
    PACKETS=$(tcpdump -r capture_fixed.pcap 2>/dev/null | wc -l)
    
    echo "📊 Статистика:"
    echo "   Файл: capture_fixed.pcap"
    echo "   Размер: $SIZE"
    echo "   Пакетов: $PACKETS"
    echo ""
    
    # Проверка offset в пакетах
    echo "🔍 Проверка фрагментов (первые 20):"
    tcpdump -r capture_fixed.pcap -nn -v 2>/dev/null | grep -E "(offset|frag)" | head -20
    echo ""
fi

echo "🔄 Конвертация PCAP..."
python3 convert_pcap_stream.py capture_fixed.pcap

if [ -f "ch1.bin" ] && [ -f "ch2.bin" ]; then
    echo ""
    echo "🖼️  Конвертация в BMP..."
    
    python3 << 'PYEOF'
import subprocess
subprocess.run(['python3', 'read_udp_log.py'], input='ch1.bin\n', text=True)
subprocess.run(['python3', 'read_udp_log.py'], input='ch2.bin\n', text=True)
PYEOF
    
    echo ""
    echo "════════════════════════════════════════════════════════════"
    echo "✅ ВСЁ ГОТОВО!"
    echo ""
    echo "📁 Результаты сохранены в: received_images/"
    echo ""
fi
