from setuptools import find_packages, setup

package_name = "mobile_base_task_manager"

setup(
    name=package_name,
    version="0.1.0",
    packages=find_packages(exclude=["test"]),
    data_files=[
        ("share/ament_index/resource_index/packages", [f"resource/{package_name}"]),
        (f"share/{package_name}", ["package.xml"]),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="li",
    maintainer_email="li@example.com",
    description="Command-line task manager for safe mobile base motion commands.",
    license="Apache-2.0",
    tests_require=["pytest"],
    entry_points={
        "console_scripts": [
            "task_manager_node = mobile_base_task_manager.task_manager_node:main",
            "task_manager_mock = mobile_base_task_manager.app:main",
        ],
    },
)
