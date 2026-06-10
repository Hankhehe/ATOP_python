// Interactive Dashboard Logic
document.addEventListener('DOMContentLoaded', function() {
    // 1. Retrieve data from JSON script tags
    const chartDataEl = document.getElementById('chart-data-raw');
    const snapshotsEl = document.getElementById('snapshots-raw');
    
    if (!chartDataEl || !snapshotsEl) return;
    
    const timeseries = JSON.parse(chartDataEl.textContent);
    const snapshots = JSON.parse(snapshotsEl.textContent);
    
    if (!snapshots || snapshots.length === 0) return;
    
    // 2. Global state
    let activeIndex = 0;
    let processSortKey = 'cpu_pct';
    let processSortAsc = false;
    let charts = {};
    
    // 3. Elements
    const snapshotSelect = document.getElementById('snapshotSelect');
    const timeSlider = document.getElementById('timeSlider');
    const selectedTimeLabel = document.getElementById('selectedTime');
    const selectedCpuLabel = document.getElementById('selectedCpu');
    const selectedMemLabel = document.getElementById('selectedMem');
    const selectedSwapLabel = document.getElementById('selectedSwap');
    const processSearch = document.getElementById('processSearch');
    const processTableBody = document.getElementById('processTableBody');
    const tableHeaders = document.querySelectorAll('.process-table th[data-sort]');
    
    // 4. Initialize controls
    // Populate select dropdown
    snapshots.forEach((snap, idx) => {
        const opt = document.createElement('option');
        opt.value = idx;
        opt.textContent = `${snap.time_label} (CPU: ${snap.cpu_pct}%, MEM: ${snap.mem_pct}%)`;
        snapshotSelect.appendChild(opt);
    });
    
    // Setup slider limits
    timeSlider.min = 0;
    timeSlider.max = snapshots.length - 1;
    timeSlider.value = 0;
    
    // 5. Initialize Chart.js
    const labels = timeseries.labels;
    
    // Common chart options
    const commonOptions = {
        responsive: true,
        maintainAspectRatio: false,
        interaction: {
            mode: 'index',
            intersect: false,
        },
        plugins: {
            legend: {
                display: false // We use custom legends or title
            },
            tooltip: {
                backgroundColor: 'rgba(15, 17, 34, 0.95)',
                titleColor: '#f3f4f6',
                bodyColor: '#e5e7eb',
                borderColor: 'rgba(255, 255, 255, 0.1)',
                borderWidth: 1,
                padding: 10,
                cornerRadius: 8,
                titleFont: { family: 'Outfit', weight: 'bold' },
                bodyFont: { family: 'Outfit' }
            }
        },
        scales: {
            x: {
                grid: {
                    color: 'rgba(255, 255, 255, 0.03)',
                },
                ticks: {
                    color: '#9ca3af',
                    font: { family: 'Outfit', size: 10 }
                }
            },
            y: {
                grid: {
                    color: 'rgba(255, 255, 255, 0.03)',
                },
                ticks: {
                    color: '#9ca3af',
                    font: { family: 'Outfit', size: 10 }
                }
            }
        },
        onClick: (event, elements) => {
            if (elements && elements.length > 0) {
                const clickedIdx = elements[0].index;
                updateActiveSnapshot(clickedIdx);
            }
        }
    };
    
    // Chart 1: CPU Chart
    const ctxCpu = document.getElementById('cpuChart').getContext('2d');
    charts.cpu = new Chart(ctxCpu, {
        type: 'line',
        data: {
            labels: labels,
            datasets: [
                {
                    label: 'User CPU %',
                    data: timeseries.cpu_user_pct,
                    borderColor: '#6366f1',
                    backgroundColor: 'rgba(99, 102, 241, 0.05)',
                    fill: true,
                    tension: 0.3,
                    borderWidth: 2,
                    pointRadius: 2,
                },
                {
                    label: 'Sys CPU %',
                    data: timeseries.cpu_sys_pct,
                    borderColor: '#a855f7',
                    backgroundColor: 'transparent',
                    tension: 0.3,
                    borderWidth: 1.5,
                    pointRadius: 1,
                },
                {
                    label: 'Wait CPU %',
                    data: timeseries.cpu_wait_pct,
                    borderColor: '#ef4444',
                    backgroundColor: 'transparent',
                    tension: 0.3,
                    borderWidth: 1,
                    pointRadius: 1,
                },
                {
                    label: 'Total CPU %',
                    data: timeseries.cpu_usage_pct,
                    borderColor: '#0ea5e9',
                    backgroundColor: 'transparent',
                    borderWidth: 2,
                    pointRadius: 3,
                    pointHoverRadius: 6,
                }
            ]
        },
        options: {
            ...commonOptions,
            scales: {
                ...commonOptions.scales,
                y: {
                    ...commonOptions.scales.y,
                    min: 0,
                    max: 100,
                    ticks: {
                        callback: function(value) { return value + '%'; },
                        color: '#9ca3af',
                        font: { family: 'Outfit', size: 10 }
                    }
                }
            }
        }
    });
    
    // Chart 2: Memory Chart
    const ctxMem = document.getElementById('memChart').getContext('2d');
    charts.mem = new Chart(ctxMem, {
        type: 'line',
        data: {
            labels: labels,
            datasets: [
                {
                    label: 'Used GB',
                    data: timeseries.mem_used_gb,
                    borderColor: '#0ea5e9',
                    backgroundColor: 'rgba(14, 165, 233, 0.1)',
                    fill: true,
                    tension: 0.2,
                    borderWidth: 2,
                    pointRadius: 2,
                },
                {
                    label: 'Cached GB',
                    data: timeseries.mem_cache_gb,
                    borderColor: '#10b981',
                    backgroundColor: 'rgba(16, 185, 129, 0.05)',
                    fill: true,
                    tension: 0.2,
                    borderWidth: 1.5,
                    pointRadius: 1,
                },
                {
                    label: 'Buffer/Slab GB',
                    data: timeseries.mem_buffer_gb,
                    borderColor: '#f59e0b',
                    backgroundColor: 'transparent',
                    tension: 0.2,
                    borderWidth: 1.5,
                    pointRadius: 1,
                },
                {
                    label: 'Swap Used GB',
                    data: timeseries.swap_used_gb,
                    borderColor: '#ec4899',
                    backgroundColor: 'transparent',
                    tension: 0.2,
                    borderWidth: 1.5,
                    pointRadius: 1,
                }
            ]
        },
        options: {
            ...commonOptions,
            scales: {
                ...commonOptions.scales,
                y: {
                    ...commonOptions.scales.y,
                    min: 0,
                    ticks: {
                        callback: function(value) { return value + ' GB'; },
                        color: '#9ca3af',
                        font: { family: 'Outfit', size: 10 }
                    }
                }
            }
        }
    });
    
    // Chart 3: Disk I/O Chart
    const ctxDisk = document.getElementById('diskChart').getContext('2d');
    charts.disk = new Chart(ctxDisk, {
        type: 'line',
        data: {
            labels: labels,
            datasets: [
                {
                    label: 'Read KB/s',
                    data: timeseries.disk_read_kb_s,
                    borderColor: '#f59e0b',
                    backgroundColor: 'rgba(245, 158, 11, 0.05)',
                    fill: true,
                    tension: 0.2,
                    borderWidth: 2,
                    pointRadius: 2,
                },
                {
                    label: 'Write KB/s',
                    data: timeseries.disk_write_kb_s,
                    borderColor: '#ef4444',
                    backgroundColor: 'rgba(239, 68, 68, 0.05)',
                    fill: true,
                    tension: 0.2,
                    borderWidth: 2,
                    pointRadius: 2,
                }
            ]
        },
        options: {
            ...commonOptions,
            scales: {
                ...commonOptions.scales,
                y: {
                    ...commonOptions.scales.y,
                    ticks: {
                        callback: function(value) { return value + ' KB/s'; },
                        color: '#9ca3af',
                        font: { family: 'Outfit', size: 10 }
                    }
                }
            }
        }
    });
    
    // Chart 4: Network Chart
    const ctxNet = document.getElementById('netChart').getContext('2d');
    charts.net = new Chart(ctxNet, {
        type: 'line',
        data: {
            labels: labels,
            datasets: [
                {
                    label: 'RX KB/s (In)',
                    data: timeseries.net_rx_kb_s,
                    borderColor: '#10b981',
                    backgroundColor: 'rgba(16, 185, 129, 0.05)',
                    fill: true,
                    tension: 0.2,
                    borderWidth: 2,
                    pointRadius: 2,
                },
                {
                    label: 'TX KB/s (Out)',
                    data: timeseries.net_tx_kb_s,
                    borderColor: '#6366f1',
                    backgroundColor: 'rgba(99, 102, 241, 0.05)',
                    fill: true,
                    tension: 0.2,
                    borderWidth: 2,
                    pointRadius: 2,
                }
            ]
        },
        options: {
            ...commonOptions,
            scales: {
                ...commonOptions.scales,
                y: {
                    ...commonOptions.scales.y,
                    ticks: {
                        callback: function(value) { return value + ' KB/s'; },
                        color: '#9ca3af',
                        font: { family: 'Outfit', size: 10 }
                    }
                }
            }
        }
    });
    
    // Helper function to draw an indicator line on charts (using simple custom highlight markers)
    function highlightChartPoints(index) {
        Object.keys(charts).forEach(key => {
            const chart = charts[key];
            
            // Set all active indices to index
            chart.setActiveElements([
                {
                    datasetIndex: chart.data.datasets.length - 1, // Highlight the primary dataset
                    index: index
                }
            ]);
            
            chart.update('none'); // Update without animation
        });
    }
    
    // 6. State management: update snapshot
    function updateActiveSnapshot(index) {
        activeIndex = parseInt(index);
        
        // Update inputs
        snapshotSelect.value = activeIndex;
        timeSlider.value = activeIndex;
        
        const snapshot = snapshots[activeIndex];
        
        // Update Labels
        selectedTimeLabel.textContent = snapshot.time_label;
        selectedCpuLabel.textContent = `${snapshot.cpu_pct}%`;
        selectedMemLabel.textContent = `${snapshot.mem_pct}%`;
        if (selectedSwapLabel) {
            selectedSwapLabel.textContent = `${snapshot.swap_pct}% (${snapshot.swap_used_gb} GB / ${snapshot.swap_total_gb} GB)`;
        }
        
        // Highlight charts
        highlightChartPoints(activeIndex);
        
        // Redraw process table
        renderProcessTable();
    }
    
    // 7. Render Processes Table
    function renderProcessTable() {
        const snapshot = snapshots[activeIndex];
        if (!snapshot) return;
        
        let procList = [...snapshot.top_processes];
        
        // Apply search query
        const query = processSearch.value.toLowerCase().trim();
        if (query) {
            procList = procList.filter(p => 
                p.name.toLowerCase().includes(query) || 
                p.cmdline.toLowerCase().includes(query) ||
                p.pid.toString().includes(query)
            );
        }
        
        // Apply sorting
        procList.sort((a, b) => {
            let valA = a[processSortKey];
            let valB = b[processSortKey];
            
            // Handle cases where fields are string but we sort alphabetically
            if (typeof valA === 'string') {
                valA = valA.toLowerCase();
                valB = valB.toLowerCase();
            }
            
            if (valA < valB) return processSortAsc ? -1 : 1;
            if (valA > valB) return processSortAsc ? 1 : -1;
            return 0;
        });
        
        // Render html
        processTableBody.innerHTML = '';
        if (procList.length === 0) {
            processTableBody.innerHTML = `<tr><td colspan="7" style="text-align: center; color: var(--text-muted); padding: 20px;">No matching processes found</td></tr>`;
            return;
        }
        
        procList.forEach(p => {
            const tr = document.createElement('tr');
            
            // Badge CPU intensity
            let cpuClass = 'low';
            if (p.cpu_pct > 50) cpuClass = 'high';
            else if (p.cpu_pct > 15) cpuClass = 'med';
            
            // Format disk io
            let diskIo = p.disk_kb_s > 0 ? `${p.disk_kb_s} KB/s` : '-';
            
            tr.innerHTML = `
                <td>${p.pid}</td>
                <td style="font-weight: 600;">${p.name}</td>
                <td><span class="badge-pct ${cpuClass}">${p.cpu_pct}%</span></td>
                <td>${p.mem_rss_mb} MB</td>
                <td>${p.swap_rss_mb} MB</td>
                <td>${diskIo}</td>
                <td class="cmd-cell" title="${p.cmdline}">${p.cmdline || p.name}</td>
            `;
            processTableBody.appendChild(tr);
        });
    }
    
    // 8. Event listeners
    snapshotSelect.addEventListener('change', (e) => {
        updateActiveSnapshot(e.target.value);
    });
    
    timeSlider.addEventListener('input', (e) => {
        updateActiveSnapshot(e.target.value);
    });
    
    processSearch.addEventListener('input', () => {
        renderProcessTable();
    });
    
    // Sorting event listeners
    tableHeaders.forEach(th => {
        th.addEventListener('click', () => {
            const key = th.getAttribute('data-sort');
            
            if (processSortKey === key) {
                // Toggle direction
                processSortAsc = !processSortAsc;
            } else {
                processSortKey = key;
                processSortAsc = false; // Default desc for CPU/MEM etc
                if (key === 'pid' || key === 'name') processSortAsc = true; // Default asc for PID/Name
            }
            
            // Update UI headers
            tableHeaders.forEach(h => {
                h.classList.remove('sort-asc', 'sort-desc');
                h.style.color = '';
            });
            th.style.color = 'var(--primary)';
            th.classList.add(processSortAsc ? 'sort-asc' : 'sort-desc');
            
            renderProcessTable();
        });
    });
    
    // 8.5. Display Toggles Logic
    const toggleCpu = document.getElementById('toggleCpu');
    const toggleMem = document.getElementById('toggleMem');
    const toggleDisk = document.getElementById('toggleDisk');
    const toggleNet = document.getElementById('toggleNet');

    function applyToggles() {
        const showCpu = toggleCpu.checked;
        const showMem = toggleMem.checked;
        const showDisk = toggleDisk.checked;
        const showNet = toggleNet.checked;

        // Toggle CPU Elements
        document.querySelectorAll('.kpi-card.cpu, .chart-card.cpu').forEach(el => {
            el.style.display = showCpu ? '' : 'none';
        });
        // Toggle Memory Elements
        document.querySelectorAll('.kpi-card.mem, .chart-card.mem').forEach(el => {
            el.style.display = showMem ? '' : 'none';
        });
        // Toggle Disk Elements
        document.querySelectorAll('.kpi-card.disk, .chart-card.disk').forEach(el => {
            el.style.display = showDisk ? '' : 'none';
        });
        // Toggle Network Elements
        document.querySelectorAll('.kpi-card.net, .chart-card.net').forEach(el => {
            el.style.display = showNet ? '' : 'none';
        });

        // Save preferences to localStorage
        localStorage.setItem('atop_show_cpu', showCpu);
        localStorage.setItem('atop_show_mem', showMem);
        localStorage.setItem('atop_show_disk', showDisk);
        localStorage.setItem('atop_show_net', showNet);
    }

    if (toggleCpu && toggleMem && toggleDisk && toggleNet) {
        // Load preferences
        toggleCpu.checked = localStorage.getItem('atop_show_cpu') !== 'false';
        toggleMem.checked = localStorage.getItem('atop_show_mem') !== 'false';
        toggleDisk.checked = localStorage.getItem('atop_show_disk') !== 'false';
        toggleNet.checked = localStorage.getItem('atop_show_net') !== 'false';

        // Add event listeners
        [toggleCpu, toggleMem, toggleDisk, toggleNet].forEach(checkbox => {
            checkbox.addEventListener('change', applyToggles);
        });

        // Initial application
        applyToggles();
    }
    
    // 9. Initial load
    updateActiveSnapshot(0);
});
