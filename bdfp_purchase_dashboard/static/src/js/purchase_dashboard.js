/** @odoo-module **/
import {registry} from "@web/core/registry";
import {useService} from "@web/core/utils/hooks";
import {Component, onMounted, useState} from "@odoo/owl";
import {loadJS} from "@web/core/assets";

const actionRegistry = registry.category("actions");

class PurchaseDashboard extends Component {
    setup() {
        super.setup();
        this.orm = useService('orm');
        this.action = useService('action');
        this.state = useState({
            sidebarCollapsed: false,
            categoryFilter: '',
            supplierFilter: '',
            dateFrom: '',
            dateTo: '',
            topCountProducts: 5,
            topCountCategory: 5,
            topCountSupplier: 5,
            categories: [],
            suppliers: [],
            poStatusCounts: {
                pending: 0,
                approved: 0,
                cancelled: 0,
                sent: 0,
                total: 0
            },
            productsSummary: [],
            isLoading: true,
            isLoadingCharts: false,
            isLoadingProducts: false
        });
        this.productsChart = null;
        this.categoryChart = null;
        this.supplierChart = null;
        this.statusPieChart = null;

        onMounted(async () => {
            try {
                this.state.isLoading = true;
                await loadJS("https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.0/chart.umd.min.js");
                await this._fetch_filter_options();
                await this.refreshAllCharts();
                await this.refreshProductsSummary();
            } finally {
                this.state.isLoading = false;
            }
        });
    }

    async _fetch_filter_options() {
        let filterOptions = await this.orm.call(
            "purchase.order.line",
            "get_purchase_filter_options",
            [],
            {}
        );
        this.state.categories = filterOptions.categories || [];
        this.state.suppliers = filterOptions.suppliers || [];
    }

    async refreshAllCharts() {
        try {
            this.state.isLoadingCharts = true;
            await this._fetch_po_status_counts();
            await this._render_status_pie_chart();
            await this._render_top_products_chart();
            await this._render_category_chart();
            await this._render_supplier_chart();
        } finally {
            this.state.isLoadingCharts = false;
        }
    }

    async refreshProductsSummary() {
        try {
            this.state.isLoadingProducts = true;
            let data = await this.orm.call(
                "purchase.order.line",
                "get_products_summary",
                [],
                {
                    category_filter: this.state.categoryFilter || false,
                    supplier_filter: this.state.supplierFilter || false,
                    date_from: this.state.dateFrom || false,
                    date_to: this.state.dateTo || false
                }
            );
            this.state.productsSummary = data || [];
        } finally {
            this.state.isLoadingProducts = false;
        }
    }

    async _fetch_po_status_counts() {
        let data = await this.orm.call(
            "purchase.order.line",
            "get_po_status_counts",
            [],
            {
                category_filter: this.state.categoryFilter || false,
                supplier_filter: this.state.supplierFilter || false,
                date_from: this.state.dateFrom || false,
                date_to: this.state.dateTo || false
            }
        );
        this.state.poStatusCounts = data;
    }

    async _render_status_pie_chart() {
        let data = await this.orm.call(
            "purchase.order.line",
            "get_po_status_chart_data",
            [],
            {
                category_filter: this.state.categoryFilter || false,
                supplier_filter: this.state.supplierFilter || false,
                date_from: this.state.dateFrom || false,
                date_to: this.state.dateTo || false
            }
        );

        if (this.statusPieChart) {
            this.statusPieChart.destroy();
        }

        const ctx = document.getElementById('statusPieChart')?.getContext('2d');
        if (!ctx) return;

        this.statusPieChart = new Chart(ctx, {
            type: 'pie',
            data: {
                labels: data.labels,
                datasets: [{
                    data: data.counts,
                    backgroundColor: [
                        'rgba(255, 206, 86, 0.8)',
                        'rgba(54, 162, 235, 0.8)',
                        'rgba(255, 159, 64, 0.8)',
                        'rgba(75, 192, 192, 0.8)',
                        'rgba(153, 102, 255, 0.8)',
                        'rgba(255, 99, 132, 0.8)'
                    ],
                    borderColor: [
                        'rgba(255, 206, 86, 1)',
                        'rgba(54, 162, 235, 1)',
                        'rgba(255, 159, 64, 1)',
                        'rgba(75, 192, 192, 1)',
                        'rgba(153, 102, 255, 1)',
                        'rgba(255, 99, 132, 1)'
                    ],
                    borderWidth: 2
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: 'bottom',
                        labels: {
                            padding: 12,
                            font: {size: 10}
                        }
                    },
                    title: {
                        display: true,
                        text: 'PO Status Distribution',
                        font: {
                            size: 14,
                            weight: 'bold'
                        }
                    },
                    tooltip: {
                        callbacks: {
                            label: function (context) {
                                const label = context.label || '';
                                const value = context.parsed || 0;
                                const total = context.dataset.data.reduce((a, b) => a + b, 0);
                                const percentage = total > 0 ? ((value / total) * 100).toFixed(1) : 0;
                                return `${label}: ${value} (${percentage}%)`;
                            }
                        }
                    }
                }
            }
        });
    }

    async _render_top_products_chart() {
        const categoryId = this.state.categoryFilter ? parseInt(this.state.categoryFilter) : false;
        const supplierId = this.state.supplierFilter ? parseInt(this.state.supplierFilter) : false;
        console.log('Filters:', {
            categoryId,
            supplierId,
            dateFrom: this.state.dateFrom,
            dateTo: this.state.dateTo
        });
        let data = await this.orm.call(
            "purchase.order.line",
            "get_top_products_by_amount",
            [
                parseInt(this.state.topCountProducts) || 5,
                this.state.categoryFilter || false,
                this.state.supplierFilter || false,
                this.state.dateFrom || false,
                this.state.dateTo || false
            ],
            {}
        );

        if (this.productsChart) {
            this.productsChart.destroy();
        }

        const ctx = document.getElementById('topProductsChart')?.getContext('2d');
        if (!ctx) return;

        this.productsChart = new Chart(ctx, {
            type: 'bar',
            data: {
                labels: data.labels,
                datasets: [{
                    label: 'Total Amount Spent',
                    data: data.amounts,
                    backgroundColor: 'rgba(102, 126, 234, 0.8)',
                    borderColor: 'rgba(102, 126, 234, 1)',
                    borderWidth: 2
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                indexAxis: 'y',
                plugins: {
                    legend: {
                        display: false
                    },
                    title: {
                        display: true,
                        text: `Top ${this.state.topCountProducts} Products by Spending`,
                        font: {
                            size: 14,
                            weight: 'bold'
                        }
                    },
                    tooltip: {
                        callbacks: {
                            label: function (context) {
                                return 'Amount: $' + context.parsed.x.toLocaleString('en-US', {
                                    minimumFractionDigits: 2,
                                    maximumFractionDigits: 2
                                });
                            }
                        }
                    }
                },
                scales: {
                    x: {
                        beginAtZero: true,
                        title: {
                            display: true,
                            text: 'Total Amount ($)',
                            font: {weight: 'bold', size: 11}
                        },
                        ticks: {
                            callback: function (value) {
                                return '$' + value.toLocaleString();
                            }
                        }
                    },
                    y: {
                        title: {
                            display: true,
                            text: 'Products',
                            font: {weight: 'bold', size: 11}
                        }
                    }
                }
            }
        });
    }

    async _render_category_chart() {
        let data = await this.orm.call(
            "purchase.order.line",
            "get_top_products_by_category",
            [
                parseInt(this.state.topCountCategory) || 5,
                this.state.categoryFilter || false,
                this.state.supplierFilter || false,
                this.state.dateFrom || false,
                this.state.dateTo || false
            ],
            {}
        );

        if (this.categoryChart) {
            this.categoryChart.destroy();
        }

        const ctx = document.getElementById('categoryChart')?.getContext('2d');
        if (!ctx) return;

        this.categoryChart = new Chart(ctx, {
            type: 'bar',
            data: {
                labels: data.labels,
                datasets: [{
                    label: 'Total Amount by Category',
                    data: data.amounts,
                    backgroundColor: [
                        'rgba(75, 192, 192, 0.8)',
                        'rgba(153, 102, 255, 0.8)',
                        'rgba(255, 159, 64, 0.8)',
                        'rgba(54, 162, 235, 0.8)',
                        'rgba(255, 99, 132, 0.8)',
                        'rgba(255, 206, 86, 0.8)',
                        'rgba(199, 199, 199, 0.8)',
                        'rgba(83, 102, 255, 0.8)',
                        'rgba(255, 99, 255, 0.8)',
                        'rgba(99, 255, 132, 0.8)'
                    ],
                    borderColor: [
                        'rgba(75, 192, 192, 1)',
                        'rgba(153, 102, 255, 1)',
                        'rgba(255, 159, 64, 1)',
                        'rgba(54, 162, 235, 1)',
                        'rgba(255, 99, 132, 1)',
                        'rgba(255, 206, 86, 1)',
                        'rgba(199, 199, 199, 1)',
                        'rgba(83, 102, 255, 1)',
                        'rgba(255, 99, 255, 1)',
                        'rgba(99, 255, 132, 1)'
                    ],
                    borderWidth: 2
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        display: false
                    },
                    title: {
                        display: true,
                        text: `Top ${this.state.topCountCategory} Product Categories`,
                        font: {
                            size: 14,
                            weight: 'bold'
                        }
                    },
                    tooltip: {
                        callbacks: {
                            label: function (context) {
                                return 'Total Spent: $' + context.parsed.y.toLocaleString('en-US', {
                                    minimumFractionDigits: 2,
                                    maximumFractionDigits: 2
                                });
                            }
                        }
                    }
                },
                scales: {
                    y: {
                        beginAtZero: true,
                        title: {
                            display: true,
                            text: 'Total Amount ($)',
                            font: {weight: 'bold', size: 11}
                        },
                        ticks: {
                            callback: function (value) {
                                return '$' + value.toLocaleString();
                            }
                        }
                    },
                    x: {
                        title: {
                            display: true,
                            text: 'Categories',
                            font: {weight: 'bold', size: 11}
                        },
                        ticks: {
                            maxRotation: 45,
                            minRotation: 45
                        }
                    }
                }
            }
        });
    }

    async _render_supplier_chart() {
        let data = await this.orm.call(
            "purchase.order.line",
            "get_top_products_by_supplier",
            [
                parseInt(this.state.topCountSupplier) || 5,
                this.state.categoryFilter || false,
                this.state.supplierFilter || false,
                this.state.dateFrom || false,
                this.state.dateTo || false
            ],
            {}
        );

        if (this.supplierChart) {
            this.supplierChart.destroy();
        }

        const ctx = document.getElementById('supplierChart')?.getContext('2d');
        if (!ctx) return;

        this.supplierChart = new Chart(ctx, {
            type: 'bar',
            data: {
                labels: data.labels,
                datasets: [{
                    label: 'Total Amount by Supplier',
                    data: data.amounts,
                    backgroundColor: [
                        'rgba(54, 162, 235, 0.8)',
                        'rgba(255, 206, 86, 0.8)',
                        'rgba(255, 99, 132, 0.8)',
                        'rgba(75, 192, 192, 0.8)',
                        'rgba(153, 102, 255, 0.8)',
                        'rgba(255, 159, 64, 0.8)',
                        'rgba(199, 199, 199, 0.8)',
                        'rgba(83, 102, 255, 0.8)',
                        'rgba(255, 99, 255, 0.8)',
                        'rgba(99, 255, 132, 0.8)'
                    ],
                    borderColor: [
                        'rgba(54, 162, 235, 1)',
                        'rgba(255, 206, 86, 1)',
                        'rgba(255, 99, 132, 1)',
                        'rgba(75, 192, 192, 1)',
                        'rgba(153, 102, 255, 1)',
                        'rgba(255, 159, 64, 1)',
                        'rgba(199, 199, 199, 1)',
                        'rgba(83, 102, 255, 1)',
                        'rgba(255, 99, 255, 1)',
                        'rgba(99, 255, 132, 1)'
                    ],
                    borderWidth: 2
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        display: false
                    },
                    title: {
                        display: true,
                        text: `Top ${this.state.topCountSupplier} Suppliers`,
                        font: {
                            size: 14,
                            weight: 'bold'
                        }
                    },
                    tooltip: {
                        callbacks: {
                            label: function (context) {
                                return 'Total Spent: $' + context.parsed.y.toLocaleString('en-US', {
                                    minimumFractionDigits: 2,
                                    maximumFractionDigits: 2
                                });
                            }
                        }
                    }
                },
                scales: {
                    y: {
                        beginAtZero: true,
                        title: {
                            display: true,
                            text: 'Total Amount ($)',
                            font: {weight: 'bold', size: 11}
                        },
                        ticks: {
                            callback: function (value) {
                                return '$' + value.toLocaleString();
                            }
                        }
                    },
                    x: {
                        title: {
                            display: true,
                            text: 'Suppliers',
                            font: {weight: 'bold', size: 11}
                        },
                        ticks: {
                            maxRotation: 45,
                            minRotation: 45
                        }
                    }
                }
            }
        });
    }

    // NEW METHOD: Handle status card clicks
    async onStatusCardClick(statusType) {
        const action = await this.orm.call(
            "purchase.order.line",
            "open_purchase_orders_by_status",
            [statusType],
            {}
        );
        this.action.doAction(action);
    }

    // Sidebar Toggle Method
    onToggleSidebar() {
        this.state.sidebarCollapsed = !this.state.sidebarCollapsed;
    }

    // Clear All Filters Method
    async onClearFilters() {
        this.state.categoryFilter = '';
        this.state.supplierFilter = '';
        this.state.dateFrom = '';
        this.state.dateTo = '';
        await this.refreshAllCharts();
        await this.refreshProductsSummary();
    }

    async onCategoryFilterChange(event) {
        this.state.categoryFilter = event.target.value;
        await this.refreshAllCharts();
        await this.refreshProductsSummary();
    }

    async onSupplierFilterChange(event) {
        this.state.supplierFilter = event.target.value;
        await this.refreshAllCharts();
        await this.refreshProductsSummary();
    }

    async onDateFromChange(event) {
        this.state.dateFrom = event.target.value;
        await this.refreshAllCharts();
        await this.refreshProductsSummary();
    }

    async onDateToChange(event) {
        this.state.dateTo = event.target.value;
        await this.refreshAllCharts();
        await this.refreshProductsSummary();
    }

    async onTopCountProductsChange(event) {
        this.state.topCountProducts = event.target.value;
        await this._render_top_products_chart();
    }

    async onTopCountCategoryChange(event) {
        this.state.topCountCategory = event.target.value;
        await this._render_category_chart();
    }

    async onTopCountSupplierChange(event) {
        this.state.topCountSupplier = event.target.value;
        await this._render_supplier_chart();
    }
}

PurchaseDashboard.template = "purchase_dashboard.PurchaseDashboard";
actionRegistry.add("purchase_dashboard_tag", PurchaseDashboard);