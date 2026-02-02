#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
NIC Optimizer - Диагностика и оптимизация сетевой карты для UDP захвата
"""

import subprocess
import re
import os


class NICOptimizer:
    """Класс для диагностики и оптимизации сетевой карты"""

    def __init__(self, interface):
        """
        Инициализация оптимизатора

        Args:
            interface: Имя сетевого интерфейса (например, 'enp0s3')
        """
        self.interface = interface
        self.diagnostics = {}
        self.recommendations = []

    def check_root(self):
        """Проверка прав root"""
        return os.geteuid() == 0

    def get_link_info(self):
        """Получить информацию о линке (скорость, duplex)"""
        try:
            result = subprocess.run(
                ['ethtool', self.interface],
                capture_output=True,
                text=True,
                timeout=5
            )

            info = {}
            for line in result.stdout.split('\n'):
                if 'Speed:' in line:
                    info['speed'] = line.split(':')[1].strip()
                elif 'Duplex:' in line:
                    info['duplex'] = line.split(':')[1].strip()
                elif 'Link detected:' in line:
                    info['link'] = line.split(':')[1].strip()

            return info
        except Exception as e:
            return {'error': str(e)}

    def get_ring_buffer(self):
        """Получить размеры ring buffer"""
        try:
            result = subprocess.run(
                ['ethtool', '-g', self.interface],
                capture_output=True,
                text=True,
                timeout=5
            )

            lines = result.stdout.split('\n')
            info = {'max': {}, 'current': {}}
            section = None

            for line in lines:
                if 'Pre-set maximums:' in line:
                    section = 'max'
                elif 'Current hardware settings:' in line:
                    section = 'current'
                elif section and 'RX:' in line and 'Mini' not in line and 'Jumbo' not in line:
                    match = re.search(r'RX:\s+(\d+)', line)
                    if match:
                        info[section]['rx'] = int(match.group(1))
                elif section and 'TX:' in line:
                    match = re.search(r'TX:\s+(\d+)', line)
                    if match:
                        info[section]['tx'] = int(match.group(1))

            return info
        except Exception as e:
            return {'error': str(e)}

    def get_flow_control(self):
        """Получить настройки flow control"""
        try:
            result = subprocess.run(
                ['ethtool', '-a', self.interface],
                capture_output=True,
                text=True,
                timeout=5
            )

            info = {}
            for line in result.stdout.split('\n'):
                if 'RX:' in line and 'Autonegotiate' not in line:
                    info['rx'] = 'on' in line.lower()
                elif 'TX:' in line:
                    info['tx'] = 'on' in line.lower()

            return info
        except Exception as e:
            return {'error': str(e)}

    def get_system_buffers(self):
        """Получить системные буферы"""
        try:
            result = subprocess.run(
                ['sysctl', 'net.core.rmem_max', 'net.core.rmem_default', 'net.core.netdev_max_backlog'],
                capture_output=True,
                text=True,
                timeout=5
            )

            info = {}
            for line in result.stdout.split('\n'):
                if 'rmem_max' in line:
                    info['rmem_max'] = int(line.split('=')[1].strip())
                elif 'rmem_default' in line:
                    info['rmem_default'] = int(line.split('=')[1].strip())
                elif 'netdev_max_backlog' in line:
                    info['netdev_max_backlog'] = int(line.split('=')[1].strip())

            return info
        except Exception as e:
            return {'error': str(e)}

    def get_offload_features(self):
        """Получить offload features"""
        try:
            result = subprocess.run(
                ['ethtool', '-k', self.interface],
                capture_output=True,
                text=True,
                timeout=5
            )

            info = {}
            for line in result.stdout.split('\n'):
                if 'generic-receive-offload:' in line:
                    info['gro'] = 'on' in line.lower()
                elif 'large-receive-offload:' in line:
                    info['lro'] = 'on' in line.lower()

            return info
        except Exception as e:
            return {'error': str(e)}

    def diagnose(self):
        """
        Полная диагностика NIC

        Returns:
            dict: Результаты диагностики с рекомендациями
        """
        self.diagnostics = {
            'interface': self.interface,
            'link': self.get_link_info(),
            'ring_buffer': self.get_ring_buffer(),
            'flow_control': self.get_flow_control(),
            'system_buffers': self.get_system_buffers(),
            'offload': self.get_offload_features()
        }

        self.recommendations = []

        # Анализ ring buffer
        ring = self.diagnostics['ring_buffer']
        if 'error' not in ring and 'max' in ring and 'current' in ring:
            if 'rx' in ring['current'] and 'rx' in ring['max']:
                if ring['current']['rx'] < ring['max']['rx']:
                    self.recommendations.append({
                        'level': 'warning',
                        'issue': f"RX buffer: {ring['current']['rx']} < {ring['max']['rx']} (максимум)",
                        'action': f"Увеличить до {ring['max']['rx']}",
                        'auto_fix': True
                    })

        # Анализ системных буферов
        buffers = self.diagnostics['system_buffers']
        if 'error' not in buffers:
            RECOMMENDED_RMEM = 134217728  # 128 MB
            RECOMMENDED_BACKLOG = 5000

            if buffers.get('rmem_max', 0) < RECOMMENDED_RMEM:
                self.recommendations.append({
                    'level': 'warning',
                    'issue': f"Системный буфер rmem_max: {buffers['rmem_max']} < {RECOMMENDED_RMEM}",
                    'action': f"Увеличить до {RECOMMENDED_RMEM} (128 MB)",
                    'auto_fix': True
                })

            if buffers.get('netdev_max_backlog', 0) < RECOMMENDED_BACKLOG:
                self.recommendations.append({
                    'level': 'info',
                    'issue': f"netdev_max_backlog: {buffers['netdev_max_backlog']} < {RECOMMENDED_BACKLOG}",
                    'action': f"Увеличить до {RECOMMENDED_BACKLOG}",
                    'auto_fix': True
                })

        # Анализ flow control
        fc = self.diagnostics['flow_control']
        if 'error' not in fc:
            if not fc.get('tx', False):
                self.recommendations.append({
                    'level': 'info',
                    'issue': "TX flow control отключен",
                    'action': "Включить для поддержки PAUSE frames",
                    'auto_fix': True
                })

        # Анализ offload features
        offload = self.diagnostics['offload']
        if 'error' not in offload:
            if offload.get('gro', False):
                self.recommendations.append({
                    'level': 'info',
                    'issue': "GRO включен (может влиять на производительность)",
                    'action': "Отключить для raw packet capture",
                    'auto_fix': True
                })
            if offload.get('lro', False):
                self.recommendations.append({
                    'level': 'info',
                    'issue': "LRO включен (может влиять на производительность)",
                    'action': "Отключить для raw packet capture",
                    'auto_fix': True
                })

        # Оценка
        if len(self.recommendations) == 0:
            self.diagnostics['status'] = 'optimal'
            self.diagnostics['message'] = "✅ NIC оптимально настроен"
        elif any(r['level'] == 'warning' for r in self.recommendations):
            self.diagnostics['status'] = 'needs_optimization'
            self.diagnostics['message'] = "⚠️ Требуется оптимизация"
        else:
            self.diagnostics['status'] = 'good'
            self.diagnostics['message'] = "ℹ️ Можно улучшить"

        self.diagnostics['recommendations'] = self.recommendations

        return self.diagnostics

    def optimize(self):
        """
        Применить оптимизации

        Returns:
            dict: Результаты оптимизации (success, messages, errors)
        """
        if not self.check_root():
            return {
                'success': False,
                'error': 'Требуются права root для оптимизации'
            }

        messages = []
        errors = []

        # 1. Увеличить RX ring buffer
        ring = self.diagnostics.get('ring_buffer', {})
        if 'max' in ring and 'current' in ring:
            max_rx = ring['max'].get('rx', 0)
            current_rx = ring['current'].get('rx', 0)

            if max_rx > 0 and current_rx < max_rx:
                try:
                    subprocess.run(
                        ['ethtool', '-G', self.interface, 'rx', str(max_rx)],
                        capture_output=True,
                        text=True,
                        timeout=5,
                        check=True
                    )
                    messages.append(f"✅ RX buffer увеличен: {current_rx} → {max_rx}")
                except subprocess.CalledProcessError as e:
                    errors.append(f"❌ Не удалось увеличить RX buffer: {e.stderr}")

        # 2. Увеличить системные буферы
        try:
            subprocess.run(['sysctl', '-w', 'net.core.rmem_max=134217728'],
                         capture_output=True, timeout=5, check=True)
            subprocess.run(['sysctl', '-w', 'net.core.rmem_default=134217728'],
                         capture_output=True, timeout=5, check=True)
            messages.append("✅ Системные буферы увеличены до 128 MB")
        except Exception as e:
            errors.append(f"❌ Не удалось увеличить системные буферы: {e}")

        # 3. Увеличить netdev_max_backlog
        try:
            subprocess.run(['sysctl', '-w', 'net.core.netdev_max_backlog=5000'],
                         capture_output=True, timeout=5, check=True)
            messages.append("✅ netdev_max_backlog увеличен до 5000")
        except Exception as e:
            errors.append(f"❌ Не удалось увеличить netdev_max_backlog: {e}")

        # 4. Включить flow control
        try:
            subprocess.run(['ethtool', '-A', self.interface, 'rx', 'on', 'tx', 'on'],
                         capture_output=True, timeout=5)
            messages.append("✅ Flow control включен (RX/TX)")
        except Exception as e:
            # Не критично, некоторые NIC не поддерживают
            messages.append(f"ℹ️ Flow control: {e}")

        # 5. Отключить GRO/LRO
        try:
            subprocess.run(['ethtool', '-K', self.interface, 'gro', 'off'],
                         capture_output=True, timeout=5)
            messages.append("✅ GRO отключен")
        except Exception:
            pass

        try:
            subprocess.run(['ethtool', '-K', self.interface, 'lro', 'off'],
                         capture_output=True, timeout=5)
            messages.append("✅ LRO отключен")
        except Exception:
            pass

        # Повторная диагностика
        self.diagnose()

        return {
            'success': len(errors) == 0,
            'messages': messages,
            'errors': errors,
            'diagnostics': self.diagnostics
        }

    def get_summary_text(self):
        """
        Получить текстовое резюме диагностики для отображения в GUI

        Returns:
            str: Форматированный текст
        """
        if not self.diagnostics:
            return "Диагностика не проведена"

        lines = []
        lines.append(f"═══ ДИАГНОСТИКА NIC: {self.interface} ═══\n")

        # Статус
        lines.append(f"Статус: {self.diagnostics.get('message', 'Неизвестно')}\n")

        # Информация о линке
        link = self.diagnostics.get('link', {})
        if 'error' not in link:
            lines.append(f"Скорость: {link.get('speed', 'N/A')}")
            lines.append(f"Duplex: {link.get('duplex', 'N/A')}")
            lines.append(f"Link: {link.get('link', 'N/A')}\n")

        # Ring buffer
        ring = self.diagnostics.get('ring_buffer', {})
        if 'error' not in ring and 'current' in ring:
            lines.append(f"RX Buffer: {ring['current'].get('rx', 'N/A')} / {ring.get('max', {}).get('rx', 'N/A')} (макс)")

            # Индикатор заполненности
            if 'current' in ring and 'max' in ring:
                current = ring['current'].get('rx', 0)
                maximum = ring['max'].get('rx', 1)
                percent = (current / maximum * 100) if maximum > 0 else 0
                if percent < 80:
                    lines.append(f"  ⚠️ Используется только {percent:.0f}% от максимума\n")
                else:
                    lines.append(f"  ✅ Оптимально ({percent:.0f}%)\n")
            else:
                lines.append("")

        # Системные буферы
        buffers = self.diagnostics.get('system_buffers', {})
        if 'error' not in buffers:
            rmem_mb = buffers.get('rmem_max', 0) / 1024 / 1024
            lines.append(f"Системный буфер: {rmem_mb:.1f} MB")
            if rmem_mb < 100:
                lines.append("  ⚠️ Слишком мал для burst traffic\n")
            else:
                lines.append("  ✅ Достаточно\n")

        # Flow control
        fc = self.diagnostics.get('flow_control', {})
        if 'error' not in fc:
            rx_status = "✅" if fc.get('rx', False) else "❌"
            tx_status = "✅" if fc.get('tx', False) else "❌"
            lines.append(f"Flow Control: RX {rx_status} / TX {tx_status}\n")

        # Рекомендации
        if self.recommendations:
            lines.append("─── РЕКОМЕНДАЦИИ ───")
            for i, rec in enumerate(self.recommendations, 1):
                icon = "⚠️" if rec['level'] == 'warning' else "ℹ️"
                lines.append(f"{i}. {icon} {rec['issue']}")
                lines.append(f"   → {rec['action']}")
        else:
            lines.append("✅ Дополнительных рекомендаций нет")

        return "\n".join(lines)


def quick_check_nic(interface):
    """
    Быстрая проверка NIC - только критичные параметры

    Args:
        interface: Имя интерфейса

    Returns:
        dict: {'status': 'ok'|'warning', 'message': str, 'needs_optimization': bool}
    """
    optimizer = NICOptimizer(interface)
    diag = optimizer.diagnose()

    critical_issues = [r for r in optimizer.recommendations if r['level'] == 'warning']

    if len(critical_issues) > 0:
        return {
            'status': 'warning',
            'message': f"⚠️ Обнаружено {len(critical_issues)} критичных проблем с NIC",
            'needs_optimization': True,
            'issues': critical_issues
        }
    elif len(optimizer.recommendations) > 0:
        return {
            'status': 'info',
            'message': f"ℹ️ NIC можно оптимизировать ({len(optimizer.recommendations)} улучшений)",
            'needs_optimization': True,
            'issues': optimizer.recommendations
        }
    else:
        return {
            'status': 'ok',
            'message': "✅ NIC оптимально настроен",
            'needs_optimization': False,
            'issues': []
        }
