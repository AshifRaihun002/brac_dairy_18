/** @odoo-module **/
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { Component, onMounted, useState } from "@odoo/owl";
import { loadJS } from "@web/core/assets";

const actionRegistry = registry.category("actions");

class UserRoleDashboard extends Component {
    setup() {
        super.setup();
        this.orm = useService('orm');
        this.action = useService('action');
        this.state = useState({
            milkFilter: 'daily',
            regionFilter: '',
            areaFilter: '',
            chillingCenterFilter: '',
            regions: [],
            areas: [],
            chilling_centers: [],
            userStats: {
                farmer: { active: 0, inactive: 0, total: 0 },
                society_manager: { active: 0, inactive: 0, total: 0 },
                model_farmer: { active: 0, inactive: 0, total: 0 }
            }
        });
        this.barChart = null;

        onMounted(async () => {
            await loadJS("https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.0/chart.umd.min.js");
            await this._fetch_data();
            await this._fetch_location_options();
            await this._render_charts();
            await this._render_milk_chart();
        });
    }

    async _fetch_data() {
        let userStats = await this.orm.call("res.partner", "get_user_role_statistics", [], {});

        // Store in state for access in click handlers
        this.state.userStats = userStats;

        // Update Farmer stats
        document.getElementById('farmer_active').textContent = userStats.farmer.active;
        document.getElementById('farmer_inactive').textContent = userStats.farmer.inactive;
        document.getElementById('farmer_total').textContent = userStats.farmer.active + userStats.farmer.inactive;

        // Update Society Manager stats
        document.getElementById('society_active').textContent = userStats.society_manager.active;
        document.getElementById('society_inactive').textContent = userStats.society_manager.inactive;
        document.getElementById('society_total').textContent = userStats.society_manager.active + userStats.society_manager.inactive;

        // Update Model Farmer stats
        document.getElementById('model_active').textContent = userStats.model_farmer.active;
        document.getElementById('model_inactive').textContent = userStats.model_farmer.inactive;
        document.getElementById('model_total').textContent = userStats.model_farmer.active + userStats.model_farmer.inactive;
    }

    async _fetch_location_options() {
        let locationOptions = await this.orm.call(
            "milk.collection.statistics",
            "get_location_options",
            [],
            {}
        );
        this.state.regions = locationOptions.regions || [];
        this.state.areas = locationOptions.areas || [];
        this.state.chilling_centers = locationOptions.chilling_centers || [];
    }

    async _render_charts() {
        let userStats = await this.orm.call("res.partner", "get_user_role_statistics", [], {});

        const pieCtx = document.getElementById('pieChart').getContext('2d');
        new Chart(pieCtx, {
            type: 'pie',
            data: {
                labels: ['Active Farmers', 'Active Managers', 'Active Model Farmers'],
                datasets: [{
                    label: 'Active Users by Role',
                    data: [
                        userStats.farmer.active,
                        userStats.society_manager.active,
                        userStats.model_farmer.active
                    ],
                    backgroundColor: [
                        'rgba(40, 167, 69, 0.8)',   // Green
                        'rgba(255, 193, 7, 0.8)',   // Yellow
                        'rgba(191, 128, 255, 0.8)', // Purple
                    ],
                    borderColor: [
                        'rgba(40, 167, 69, 1)',
                        'rgba(255, 193, 7, 1)',
                        'rgba(191, 128, 255, 1)',
                    ],
                    borderWidth: 2
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        display: true,
                        position: 'bottom'
                    },
                    title: {
                        display: true,
                        text: 'Active Users Distribution by Role',
                        font: {
                            size: 16,
                            weight: 'bold'
                        }
                    }
                }
            }
        });
    }

    async _render_milk_chart() {
        let milkData = await this.orm.call(
            "milk.collection.statistics",
            "get_milk_quantity_statistics",
            [
                this.state.milkFilter,
                this.state.regionFilter || false,
                this.state.areaFilter || false,
                this.state.chillingCenterFilter || false
            ],
            {}
        );

        if (this.barChart) {
            this.barChart.destroy();
        }

        const barCtx = document.getElementById('barChart').getContext('2d');
        this.barChart = new Chart(barCtx, {
            type: 'bar',
            data: {
                labels: milkData.labels,
                datasets: [{
                    label: 'Milk Quantity (Liters)',
                    data: milkData.quantities,
                    backgroundColor: 'rgba(54, 162, 235, 0.8)',
                    borderColor: 'rgba(54, 162, 235, 1)',
                    borderWidth: 2
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    y: {
                        beginAtZero: true,
                        title: {
                            display: true,
                            text: 'Quantity (Liters)'
                        }
                    },
                    x: {
                        title: {
                            display: true,
                            text: this._getXAxisLabel()
                        }
                    }
                },
                plugins: {
                    legend: {
                        display: true,
                        position: 'top'
                    },
                    title: {
                        display: true,
                        text: this._getChartTitle(),
                        font: {
                            size: 16,
                            weight: 'bold'
                        }
                    }
                }
            }
        });
    }

    _getFilterLabel() {
        const labels = {
            'daily': 'Daily View',
            'weekly': 'Weekly View',
            'monthly': 'Monthly View',
            'yearly': 'Yearly View'
        };
        return labels[this.state.milkFilter] || 'Daily View';
    }

    _getXAxisLabel() {
        const labels = {
            'daily': 'Time of Day',
            'weekly': 'Day of Week',
            'monthly': 'Day of Month',
            'yearly': 'Month'
        };
        return labels[this.state.milkFilter] || 'Period';
    }

    _getChartTitle() {
        let title = `Milk Collection - ${this._getFilterLabel()}`;

        const locationParts = [];

        if (this.state.regionFilter) {
            const region = this.state.regions.find(r => r.id === parseInt(this.state.regionFilter));
            if (region) locationParts.push(`Region: ${region.name}`);
        }

        if (this.state.areaFilter) {
            const area = this.state.areas.find(a => a.id === parseInt(this.state.areaFilter));
            if (area) locationParts.push(`Area: ${area.name}`);
        }

        if (this.state.chillingCenterFilter) {
            const cc = this.state.chilling_centers.find(c => c.id === parseInt(this.state.chillingCenterFilter));
            if (cc) locationParts.push(`Chilling Center: ${cc.name}`);
        }

        if (locationParts.length > 0) {
            title += ` (${locationParts.join(', ')})`;
        }

        return title;
    }

    // NEW METHOD: Handle user card clicks
    async onUserCardClick(roleType, statusType) {
        const action = await this.orm.call(
            "res.partner",
            "open_users_by_role_and_status",
            [roleType, statusType],
            {}
        );
        this.action.doAction(action);
    }

    async onFilterChange(event) {
        this.state.milkFilter = event.target.value;
        await this._render_milk_chart();
    }

    async onLocationFilterChange(event) {
        const filterName = event.target.name;
        const filterValue = event.target.value;

        if (filterName === 'region_filter') {
            this.state.regionFilter = filterValue;
            this.state.areaFilter = '';
            this.state.chillingCenterFilter = '';
        } else if (filterName === 'area_filter') {
            this.state.areaFilter = filterValue;
            this.state.chillingCenterFilter = '';
        } else if (filterName === 'chilling_center_filter') {
            this.state.chillingCenterFilter = filterValue;
        }

        await this._render_milk_chart();
    }
}

UserRoleDashboard.template = "bdfp_milk_procurement.UserRoleDashboard";
actionRegistry.add("user_role_dashboard_tag", UserRoleDashboard);