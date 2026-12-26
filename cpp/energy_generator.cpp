#include <iostream>
#include <random>
#include <ctime>
#include <string>
using namespace std;

// Generate random power readings in watts
int generatePower(int min, int max) {
    static mt19937 generator(random_device{}());
    uniform_int_distribution<int> range(min, max);

    return range(generator);
}

// Get the current date and time in UTC
string getTimestamp() {
    time_t now = time(nullptr);
    tm* utc = gmtime(&now);
    char timestamp[25];

    if (utc == nullptr || strftime(timestamp, sizeof(timestamp),
                                   "%Y-%m-%dT%H:%M:%SZ", utc) == 0) {
        return "";
    }

    return timestamp;
}

int main() {
    string timestamp = getTimestamp();

    if (timestamp.empty()) {
        cerr << "Unable to generate timestamp.\n";
        return 1;
    }

    // Generate power readings for four appliances
    int refrigerator = generatePower(100, 200);
    int television = generatePower(50, 150);
    int washingMachine = generatePower(200, 800);
    int airConditioner = generatePower(700, 1500);

    // Display generated data in JSON format
    cout << "{\"timestamp\":\"" << timestamp << "\","
         << "\"refrigerator\":" << refrigerator << ","
         << "\"television\":" << television << ","
         << "\"washing_machine\":" << washingMachine << ","
         << "\"air_conditioner\":" << airConditioner << "}\n";

    return 0;
}