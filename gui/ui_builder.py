#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
UI Builder - Построение интерфейса MainWindow (v2 с dropdown выбором IP)
"""

import os
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGroupBox, 
                             QLabel, QLineEdit, QPushButton, QComboBox,
                             QTextEdit, QProgressBar, QSpinBox, QCheckBox,
                             QListWidget, QListWidgetItem)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont
from config import *


def build_ui(window):
    """
    Построение пользовательского интерфейса
    
    Args:
        window: Экземпляр MainWindow
    """
    central_widget = QWidget()
    window.setCentralWidget(central_widget)
    main_layout = QVBoxLayout(central_widget)
    
    # === НАСТРОЙКИ ЗАХВАТА ===
    settings_group = QGroupBox("Настройки захвата")
    settings_layout = QVBoxLayout()
    
    # Интерфейс
    iface_layout = QHBoxLayout()
    iface_layout.addWidget(QLabel("Сетевой интерфейс:"))
    window.iface_combo = QComboBox()
    window.iface_combo.setMinimumWidth(200)
    iface_layout.addWidget(window.iface_combo)
    refresh_btn = QPushButton("🔄 Обновить")
    refresh_btn.clicked.connect(window.load_interfaces)
    iface_layout.addWidget(refresh_btn)

    # Кнопки диагностики и оптимизации NIC
    window.diagnose_nic_btn = QPushButton("🔍 Диагностика NIC")
    window.diagnose_nic_btn.clicked.connect(window.diagnose_nic)
    window.diagnose_nic_btn.setToolTip("Проверить настройки сетевой карты для UDP захвата")
    iface_layout.addWidget(window.diagnose_nic_btn)

    window.optimize_nic_btn = QPushButton("⚡ Оптимизировать NIC")
    window.optimize_nic_btn.clicked.connect(window.optimize_nic)
    window.optimize_nic_btn.setToolTip("Применить оптимальные настройки NIC (требуется root)")
    iface_layout.addWidget(window.optimize_nic_btn)

    iface_layout.addStretch()
    settings_layout.addLayout(iface_layout)

    # Статус NIC (индикатор)
    window.nic_status_label = QLabel("NIC: не проверен")
    window.nic_status_label.setStyleSheet("color: gray; font-size: 10px;")
    settings_layout.addWidget(window.nic_status_label)
    
    # === ДВЕ ГРУППЫ ПАРАМЕТРОВ В РЯД ===
    params_container = QHBoxLayout()
    
    # === НАСТРАИВАЕМЫЕ ПАРАМЕТРЫ (СЛЕВА) ===
    adjustable_group = QGroupBox("⚙️ Настраиваемые параметры")
    adjustable_group.setStyleSheet("QGroupBox { font-weight: bold; }")
    adjustable_group.setMaximumWidth(360)
    adjustable_layout = QHBoxLayout()
    
    # === ЛЕВАЯ ЧАСТЬ: IP адреса ===
    left_adjustable = QVBoxLayout()
    
    # IP УС
    ip_us_adj_layout = QVBoxLayout()
    ip_us_adj_layout.addWidget(QLabel("IP УС:"))
    
    ip_us_adj1_layout = QHBoxLayout()
    ip_us_adj1_layout.addWidget(QLabel("IP1:"))
    window.ip_us_adj1_edit = QLineEdit(DEFAULT_IP_US_ADJ1)
    window.ip_us_adj1_edit.setMaximumWidth(100)
    ip_us_adj1_layout.addWidget(window.ip_us_adj1_edit)
    ip_us_adj1_layout.addStretch()
    ip_us_adj_layout.addLayout(ip_us_adj1_layout)
    
    ip_us_adj2_layout = QHBoxLayout()
    ip_us_adj2_layout.addWidget(QLabel("IP2:"))
    window.ip_us_adj2_edit = QLineEdit(DEFAULT_IP_US_ADJ2)
    window.ip_us_adj2_edit.setMaximumWidth(100)
    ip_us_adj2_layout.addWidget(window.ip_us_adj2_edit)
    ip_us_adj2_layout.addStretch()
    ip_us_adj_layout.addLayout(ip_us_adj2_layout)
    
    left_adjustable.addLayout(ip_us_adj_layout)
    left_adjustable.addSpacing(10)
    
    # IP ВУС
    ip_vus_adj_layout = QVBoxLayout()
    ip_vus_adj_layout.addWidget(QLabel("IP ВУС:"))
    
    ip_vus_adj1_layout = QHBoxLayout()
    ip_vus_adj1_layout.addWidget(QLabel("IP1:"))
    window.ip_vus_adj1_edit = QLineEdit(DEFAULT_IP_VUS_ADJ1)
    window.ip_vus_adj1_edit.setMaximumWidth(100)
    ip_vus_adj1_layout.addWidget(window.ip_vus_adj1_edit)
    ip_vus_adj1_layout.addStretch()
    ip_vus_adj_layout.addLayout(ip_vus_adj1_layout)
    
    ip_vus_adj2_layout = QHBoxLayout()
    ip_vus_adj2_layout.addWidget(QLabel("IP2:"))
    window.ip_vus_adj2_edit = QLineEdit(DEFAULT_IP_VUS_ADJ2)
    window.ip_vus_adj2_edit.setMaximumWidth(100)
    ip_vus_adj2_layout.addWidget(window.ip_vus_adj2_edit)
    ip_vus_adj2_layout.addStretch()
    ip_vus_adj_layout.addLayout(ip_vus_adj2_layout)
    
    left_adjustable.addLayout(ip_vus_adj_layout)
    left_adjustable.addStretch()
    
    adjustable_layout.addLayout(left_adjustable)
    
    # === ПРАВАЯ ЧАСТЬ: Порты и сеть ===
    right_adjustable = QVBoxLayout()
    
    # Порты УС
    port_us_layout = QVBoxLayout()
    port_us_layout.addWidget(QLabel("Порт УС:"))
    
    port1_layout = QHBoxLayout()
    port1_layout.addWidget(QLabel("Порт 1:"))
    window.port_us1_spin = QSpinBox()
    window.port_us1_spin.setRange(1, 65535)
    window.port_us1_spin.setValue(DEFAULT_PORT_US1)
    window.port_us1_spin.setMaximumWidth(80)
    port1_layout.addWidget(window.port_us1_spin)
    port1_layout.addStretch()
    port_us_layout.addLayout(port1_layout)
    
    port2_layout = QHBoxLayout()
    port2_layout.addWidget(QLabel("Порт 2:"))
    window.port_us2_spin = QSpinBox()
    window.port_us2_spin.setRange(1, 65535)
    window.port_us2_spin.setValue(DEFAULT_PORT_US2)
    window.port_us2_spin.setMaximumWidth(80)
    port2_layout.addWidget(window.port_us2_spin)
    port2_layout.addStretch()
    port_us_layout.addLayout(port2_layout)
    
    right_adjustable.addLayout(port_us_layout)
    right_adjustable.addSpacing(10)
    
    # Сетевые параметры
    network_layout = QVBoxLayout()
    network_layout.addWidget(QLabel("Сетевые параметры:"))
    
    subnet_layout = QHBoxLayout()
    subnet_layout.addWidget(QLabel("Маска:"))
    window.subnet_edit = QLineEdit(DEFAULT_SUBNET_MASK)
    window.subnet_edit.setMaximumWidth(100)
    subnet_layout.addWidget(window.subnet_edit)
    subnet_layout.addStretch()
    network_layout.addLayout(subnet_layout)
    
    gateway_layout = QHBoxLayout()
    gateway_layout.addWidget(QLabel("Шлюз:"))
    window.gateway_edit = QLineEdit(DEFAULT_GATEWAY)
    window.gateway_edit.setMaximumWidth(100)
    gateway_layout.addWidget(window.gateway_edit)
    gateway_layout.addStretch()
    network_layout.addLayout(gateway_layout)
    
    right_adjustable.addLayout(network_layout)
    right_adjustable.addStretch()
    
    adjustable_layout.addLayout(right_adjustable)
    
    adjustable_group.setLayout(adjustable_layout)
    params_container.addWidget(adjustable_group)
    
    # === ПОСТОЯННЫЕ ПАРАМЕТРЫ (СПРАВА) ===
    permanent_group = QGroupBox("📌 Постоянные параметры")
    permanent_group.setStyleSheet("QGroupBox { font-weight: bold; }")
    permanent_layout = QVBoxLayout()
    
    # IP УС (Устройство Связи - источники)
    ip_us_layout = QVBoxLayout()
    ip_us_layout.addWidget(QLabel("IP УС постоянный:"))
    
    ip_us1_layout = QHBoxLayout()
    ip_us1_layout.addWidget(QLabel("IP1:"))
    window.ip_us1_edit = QLineEdit(DEFAULT_IP_US_PERM1)
    window.ip_us1_edit.setMaximumWidth(150)
    ip_us1_layout.addWidget(window.ip_us1_edit)
    ip_us1_layout.addStretch()
    ip_us_layout.addLayout(ip_us1_layout)
    
    ip_us2_layout = QHBoxLayout()
    ip_us2_layout.addWidget(QLabel("IP2:"))
    window.ip_us2_edit = QLineEdit(DEFAULT_IP_US_PERM2)
    window.ip_us2_edit.setMaximumWidth(150)
    ip_us2_layout.addWidget(window.ip_us2_edit)
    ip_us2_layout.addStretch()
    ip_us_layout.addLayout(ip_us2_layout)
    
    permanent_layout.addLayout(ip_us_layout)
    permanent_layout.addSpacing(10)
    
    # IP ВУС (Вычислительное Устройство Связи - приёмник)
    ip_vus_layout = QVBoxLayout()
    ip_vus_layout.addWidget(QLabel("IP ВУС постоянный:"))
    
    ip_vus1_layout = QHBoxLayout()
    ip_vus1_layout.addWidget(QLabel("IP1:"))
    window.ip_vus1_edit = QLineEdit(DEFAULT_IP_VUS_PERM1)
    window.ip_vus1_edit.setMaximumWidth(150)
    ip_vus1_layout.addWidget(window.ip_vus1_edit)
    ip_vus1_layout.addStretch()
    ip_vus_layout.addLayout(ip_vus1_layout)
    
    ip_vus2_layout = QHBoxLayout()
    ip_vus2_layout.addWidget(QLabel("IP2:"))
    window.ip_vus2_edit = QLineEdit(DEFAULT_IP_VUS_PERM2)
    window.ip_vus2_edit.setMaximumWidth(150)
    ip_vus2_layout.addWidget(window.ip_vus2_edit)
    ip_vus2_layout.addStretch()
    ip_vus_layout.addLayout(ip_vus2_layout)
    
    permanent_layout.addLayout(ip_vus_layout)
    permanent_layout.addStretch()
    
    permanent_group.setLayout(permanent_layout)
    permanent_group.setMaximumWidth(220)
    params_container.addWidget(permanent_group)
    
    # === КОЛОНКА 3: УПРАВЛЕНИЕ УС С DROPDOWN ===
    us_control_group = QGroupBox("🔧 Управление УС через TCP")
    us_control_group.setStyleSheet("QGroupBox { font-weight: bold; }")
    
    # ГОРИЗОНТАЛЬНЫЙ layout для всех элементов
    us_control_main_layout = QHBoxLayout()
    
    # === КОЛОНКА 1: КОМАНДЫ ===
    us_commands_layout = QVBoxLayout()
    
    commands_label = QLabel("Команды:")
    commands_label.setStyleSheet("font-weight: bold; font-size: 10px;")
    us_commands_layout.addWidget(commands_label)
    
    # Все команды списком
    window.cmd_vus1_check = QCheckBox("IP ВУС 1")
    window.cmd_vus1_check.setChecked(True)
    window.cmd_vus1_check.setStyleSheet("font-size: 9px;")
    us_commands_layout.addWidget(window.cmd_vus1_check)
    
    window.cmd_vus2_check = QCheckBox("IP ВУС 2")
    window.cmd_vus2_check.setChecked(True)
    window.cmd_vus2_check.setStyleSheet("font-size: 9px;")
    us_commands_layout.addWidget(window.cmd_vus2_check)
    
    window.cmd_port1_check = QCheckBox("Порт UDP 1")
    window.cmd_port1_check.setChecked(True)
    window.cmd_port1_check.setStyleSheet("font-size: 9px;")
    us_commands_layout.addWidget(window.cmd_port1_check)
    
    window.cmd_port2_check = QCheckBox("Порт UDP 2")
    window.cmd_port2_check.setChecked(True)
    window.cmd_port2_check.setStyleSheet("font-size: 9px;")
    us_commands_layout.addWidget(window.cmd_port2_check)
    
    window.cmd_mask_check = QCheckBox("Маска")
    window.cmd_mask_check.setChecked(True)
    window.cmd_mask_check.setStyleSheet("font-size: 9px;")
    us_commands_layout.addWidget(window.cmd_mask_check)
    
    window.cmd_gateway_check = QCheckBox("Шлюз")
    window.cmd_gateway_check.setChecked(True)
    window.cmd_gateway_check.setStyleSheet("font-size: 9px;")
    us_commands_layout.addWidget(window.cmd_gateway_check)
    
    window.cmd_ip_us1_check = QCheckBox("IP УС 1")
    window.cmd_ip_us1_check.setChecked(False)
    window.cmd_ip_us1_check.setStyleSheet("font-size: 9px;")
    us_commands_layout.addWidget(window.cmd_ip_us1_check)
    
    window.cmd_ip_us2_check = QCheckBox("IP УС 2")
    window.cmd_ip_us2_check.setChecked(False)
    window.cmd_ip_us2_check.setStyleSheet("font-size: 9px;")
    us_commands_layout.addWidget(window.cmd_ip_us2_check)
    
    us_commands_layout.addStretch()
    us_control_main_layout.addLayout(us_commands_layout)
    
    # Отступ
    us_control_main_layout.addSpacing(15)
    
    # === КОЛОНКА 2: ПОДКЛЮЧЕНИЕ И КНОПКИ ===
    us_actions_layout = QVBoxLayout()
    
    # Статус
    window.us_status_label = QLabel("⚪ Не подключен")
    window.us_status_label.setStyleSheet("color: #808080; font-weight: bold; font-size: 10px;")
    us_actions_layout.addWidget(window.us_status_label)
    
    # Кнопка подключения
    window.connect_us_btn = QPushButton("🔌 Подключиться")
    window.connect_us_btn.setStyleSheet("background-color: #0078D4; color: white; font-weight: bold; padding: 5px; font-size: 10px;")
    window.connect_us_btn.setMaximumWidth(150)
    window.connect_us_btn.clicked.connect(window.toggle_us_connection)
    us_actions_layout.addWidget(window.connect_us_btn)
    
    # Порт TCP
    port_row = QHBoxLayout()
    port_label = QLabel("TCP:")
    port_label.setStyleSheet("font-size: 9px;")
    port_row.addWidget(port_label)
    window.tcp_port_spin = QSpinBox()
    window.tcp_port_spin.setRange(1, 65535)
    window.tcp_port_spin.setValue(DEFAULT_TCP_PORT)
    window.tcp_port_spin.setMaximumWidth(70)
    window.tcp_port_spin.setStyleSheet("font-size: 9px;")
    port_row.addWidget(window.tcp_port_spin)
    port_row.addStretch()
    us_actions_layout.addLayout(port_row)
    
    us_actions_layout.addSpacing(6)
    
    # Кнопки действий
    window.send_to_us_btn = QPushButton("📤 Отправить")
    window.send_to_us_btn.setStyleSheet("background-color: #0078D4; color: white; font-weight: bold; padding: 4px; font-size: 9px;")
    window.send_to_us_btn.setMaximumWidth(120)
    window.send_to_us_btn.setEnabled(False)
    window.send_to_us_btn.clicked.connect(window.send_commands_to_us)
    us_actions_layout.addWidget(window.send_to_us_btn)
    
    window.save_eeprom_btn = QPushButton("💾 EEPROM")
    window.save_eeprom_btn.setStyleSheet("background-color: #00AA00; color: white; font-weight: bold; padding: 4px; font-size: 9px;")
    window.save_eeprom_btn.setMaximumWidth(120)
    window.save_eeprom_btn.setEnabled(False)
    window.save_eeprom_btn.clicked.connect(window.save_to_eeprom)
    us_actions_layout.addWidget(window.save_eeprom_btn)
    
    window.read_from_us_btn = QPushButton("📥 Прочитать")
    window.read_from_us_btn.setStyleSheet("background-color: #0078D4; color: white; font-weight: bold; padding: 4px; font-size: 9px;")
    window.read_from_us_btn.setMaximumWidth(120)
    window.read_from_us_btn.setEnabled(False)
    window.read_from_us_btn.clicked.connect(window.read_from_us)
    us_actions_layout.addWidget(window.read_from_us_btn)
    
    window.update_fields_btn = QPushButton("🔄 Обновить")
    window.update_fields_btn.setStyleSheet("background-color: #0078D4; color: white; font-weight: bold; padding: 4px; font-size: 9px;")
    window.update_fields_btn.setMaximumWidth(120)
    window.update_fields_btn.setEnabled(False)
    window.update_fields_btn.clicked.connect(window.update_fields_from_us)
    us_actions_layout.addWidget(window.update_fields_btn)
    
    window.clear_eeprom_btn = QPushButton("🗑️ Очистить")
    window.clear_eeprom_btn.setStyleSheet("background-color: #CC0000; color: white; font-weight: bold; padding: 4px; font-size: 9px;")
    window.clear_eeprom_btn.setMaximumWidth(120)
    window.clear_eeprom_btn.setEnabled(False)
    window.clear_eeprom_btn.clicked.connect(window.clear_eeprom)
    us_actions_layout.addWidget(window.clear_eeprom_btn)

    us_actions_layout.addSpacing(6)

    # Кнопки теста каналов
    window.test_ch1_btn = QPushButton("Тест Канал 1")
    window.test_ch1_btn.setStyleSheet("background-color: #4CAF50; color: white; font-weight: bold; padding: 4px; font-size: 9px;")
    window.test_ch1_btn.setMaximumWidth(120)
    window.test_ch1_btn.setEnabled(False)
    window.test_ch1_btn.clicked.connect(window.toggle_test_ch1)
    us_actions_layout.addWidget(window.test_ch1_btn)

    window.test_ch2_btn = QPushButton("Тест Канал 2")
    window.test_ch2_btn.setStyleSheet("background-color: #4CAF50; color: white; font-weight: bold; padding: 4px; font-size: 9px;")
    window.test_ch2_btn.setMaximumWidth(120)
    window.test_ch2_btn.setEnabled(False)
    window.test_ch2_btn.clicked.connect(window.toggle_test_ch2)
    us_actions_layout.addWidget(window.test_ch2_btn)

    us_actions_layout.addStretch()
    us_control_main_layout.addLayout(us_actions_layout)
    
    # Отступ
    us_control_main_layout.addSpacing(15)
    
    # === КОЛОНКА 3: ВЫБОР IP ДЛЯ ПОДКЛЮЧЕНИЯ ===
    ip_selection_layout = QVBoxLayout()
    
    ip_selection_label = QLabel("Выбор IP:")
    ip_selection_label.setStyleSheet("font-weight: bold; font-size: 10px;")
    ip_selection_layout.addWidget(ip_selection_label)
    
    # QListWidget с checkbox для каждого IP (динамические метки)
    window.ip_selection_list = QListWidget()
    window.ip_selection_list.setMaximumHeight(110)
    window.ip_selection_list.setMaximumWidth(220)
    window.ip_selection_list.setStyleSheet("font-size: 9px;")

    # 4 фиксированных пункта — IP берётся из полей ввода
    ip_labels = ["IP УС 1 Пост.", "IP УС 2 Пост.", "IP УС 1 Перем.", "IP УС 2 Перем."]
    for label in ip_labels:
        item = QListWidgetItem(label)
        item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
        item.setCheckState(Qt.Checked)
        window.ip_selection_list.addItem(item)
    
    ip_selection_layout.addWidget(window.ip_selection_list)
    
    # Checkbox "Автоиспользование реальных IP УС"
    window.auto_use_real_ips_check = QCheckBox("✓ Авто IP УС")
    window.auto_use_real_ips_check.setChecked(AUTO_USE_REAL_IPS)
    window.auto_use_real_ips_check.setStyleSheet("font-size: 8px; color: #0066CC; font-weight: bold;")
    window.auto_use_real_ips_check.setToolTip("Автоматически использовать реальные IP УС после чтения")
    ip_selection_layout.addWidget(window.auto_use_real_ips_check)
    
    ip_selection_layout.addStretch()
    us_control_main_layout.addLayout(ip_selection_layout)
    
    # Отступ
    us_control_main_layout.addSpacing(15)
    
    # === КОЛОНКА 4: РЕАЛЬНЫЕ IP УС ===
    real_ips_layout = QVBoxLayout()
    
    real_ips_label = QLabel("📊 Реальные IP УС:")
    real_ips_label.setStyleSheet("font-weight: bold; font-size: 10px; color: #0066CC;")
    real_ips_layout.addWidget(real_ips_label)
    
    window.real_ip_us1_label = QLabel("IP УС 1: ---")
    window.real_ip_us1_label.setStyleSheet("font-size: 8px; color: #0066CC;")
    real_ips_layout.addWidget(window.real_ip_us1_label)
    
    window.real_ip_us2_label = QLabel("IP УС 2: ---")
    window.real_ip_us2_label.setStyleSheet("font-size: 8px; color: #0066CC;")
    real_ips_layout.addWidget(window.real_ip_us2_label)
    
    window.real_ip_vus1_label = QLabel("IP ВУС 1: ---")
    window.real_ip_vus1_label.setStyleSheet("font-size: 8px; color: #0066CC;")
    real_ips_layout.addWidget(window.real_ip_vus1_label)
    
    window.real_ip_vus2_label = QLabel("IP ВУС 2: ---")
    window.real_ip_vus2_label.setStyleSheet("font-size: 8px; color: #0066CC;")
    real_ips_layout.addWidget(window.real_ip_vus2_label)
    
    window.real_gateway_label = QLabel("Шлюз: ---")
    window.real_gateway_label.setStyleSheet("font-size: 8px; color: #0066CC;")
    real_ips_layout.addWidget(window.real_gateway_label)
    
    real_ips_layout.addStretch()
    us_control_main_layout.addLayout(real_ips_layout)
    
    us_control_group.setLayout(us_control_main_layout)
    params_container.addWidget(us_control_group)
    
    settings_layout.addLayout(params_container)
    
    # Выходная папка
    folder_layout = QHBoxLayout()
    folder_layout.addWidget(QLabel("Выходная папка:"))
    window.folder_edit = QLineEdit(DEFAULT_OUTPUT_DIR)
    folder_layout.addWidget(window.folder_edit)
    browse_btn = QPushButton("📁 Обзор...")
    browse_btn.clicked.connect(window.browse_folder)
    folder_layout.addWidget(browse_btn)
    settings_layout.addLayout(folder_layout)
    
    settings_group.setLayout(settings_layout)
    main_layout.addWidget(settings_group)
    
    # === УПРАВЛЕНИЕ ===
    control_group = QGroupBox("Управление")
    control_layout = QHBoxLayout()
    
    window.start_btn = QPushButton("▶ НАЧАТЬ ЗАХВАТ")
    window.start_btn.setStyleSheet("background-color: #4CAF50; color: white; font-weight: bold; padding: 10px;")
    window.start_btn.clicked.connect(window.start_capture)
    control_layout.addWidget(window.start_btn)
    
    window.stop_btn = QPushButton("⏹ ОСТАНОВИТЬ")
    window.stop_btn.setStyleSheet("background-color: #f44336; color: white; font-weight: bold; padding: 10px;")
    window.stop_btn.setEnabled(False)
    window.stop_btn.clicked.connect(window.stop_capture)
    control_layout.addWidget(window.stop_btn)
    
    window.convert_btn = QPushButton("🔄 КОНВЕРТИРОВАТЬ")
    window.convert_btn.setStyleSheet("background-color: #2196F3; color: white; font-weight: bold; padding: 10px;")
    window.convert_btn.clicked.connect(window.manual_convert)
    control_layout.addWidget(window.convert_btn)
    
    control_layout.addStretch()
    
    # Статус
    control_layout.addWidget(QLabel("Статус:"))
    window.status_label = QLabel("⚪ Ожидание")
    window.status_label.setStyleSheet("font-weight: bold; font-size: 14px;")
    control_layout.addWidget(window.status_label)
    
    control_group.setLayout(control_layout)
    main_layout.addWidget(control_group)
    
    # === СТАТИСТИКА ===
    stats_group = QGroupBox("Статистика в реальном времени")
    stats_layout = QVBoxLayout()
    
    # Канал 1
    ch1_layout = QHBoxLayout()
    ch1_title = QLabel("Канал 1 (30001):")
    ch1_title.setStyleSheet("font-weight: bold;")
    ch1_layout.addWidget(ch1_title)
    window.ch1_label = QLabel("0 пакетов | 0 МБ")
    window.ch1_label.setStyleSheet("font-size: 14px; font-weight: bold; color: #00AA00;")
    window.ch1_label.setMinimumWidth(300)
    ch1_layout.addWidget(window.ch1_label)
    ch1_layout.addStretch()
    stats_layout.addLayout(ch1_layout)

    # Канал 2
    ch2_layout = QHBoxLayout()
    ch2_title = QLabel("Канал 2 (30002):")
    ch2_title.setStyleSheet("font-weight: bold;")
    ch2_layout.addWidget(ch2_title)
    window.ch2_label = QLabel("0 пакетов | 0 МБ")
    window.ch2_label.setStyleSheet("font-size: 14px; font-weight: bold; color: #00AA00;")
    window.ch2_label.setMinimumWidth(300)
    ch2_layout.addWidget(window.ch2_label)
    ch2_layout.addStretch()
    stats_layout.addLayout(ch2_layout)
    
    # Время и скорость
    time_layout = QHBoxLayout()
    time_layout.addWidget(QLabel("Время работы:"))
    window.time_label = QLabel("00:00:00")
    window.time_label.setStyleSheet("font-weight: bold;")
    time_layout.addWidget(window.time_label)
    time_layout.addWidget(QLabel("    Скорость:"))
    window.speed_label = QLabel("0 Мбит/с")
    window.speed_label.setStyleSheet("font-weight: bold;")
    time_layout.addWidget(window.speed_label)
    time_layout.addStretch()
    stats_layout.addLayout(time_layout)
    
    stats_group.setLayout(stats_layout)
    main_layout.addWidget(stats_group)
    
    # === ЛОГ ===
    log_group = QGroupBox("Лог вывода")
    log_layout = QVBoxLayout()
    
    window.log_text = QTextEdit()
    window.log_text.setReadOnly(True)
    window.log_text.setFont(QFont("Monospace", 9))
    log_layout.addWidget(window.log_text)
    
    log_buttons = QHBoxLayout()
    clear_log_btn = QPushButton("🗑️ Очистить лог")
    clear_log_btn.clicked.connect(window.clear_log)
    log_buttons.addWidget(clear_log_btn)
    
    export_log_btn = QPushButton("💾 Экспорт лога")
    export_log_btn.clicked.connect(window.export_log)
    log_buttons.addWidget(export_log_btn)
    
    log_buttons.addStretch()
    
    help_btn = QPushButton("❓ Справка")
    help_btn.clicked.connect(window.show_help)
    log_buttons.addWidget(help_btn)
    
    about_btn = QPushButton("ℹ️ О программе")
    about_btn.clicked.connect(window.show_about)
    log_buttons.addWidget(about_btn)
    
    log_layout.addLayout(log_buttons)
    
    log_group.setLayout(log_layout)
    main_layout.addWidget(log_group)
    
    # === ИНИЦИАЛИЗАЦИЯ LOGGER ===
    from utils import Logger
    window.logger = Logger(window.log_text)