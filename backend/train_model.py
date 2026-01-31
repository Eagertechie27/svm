import pandas as pd
import pickle
from sklearn.svm import SVC
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import accuracy_score

MODEL_OUTPUT_PATH = "anti_spoof_model.pkl"
SCALER_OUTPUT_PATH = "scaler.pkl"

if __name__ == "__main__":
    # Load the pre-split datasets
    train_df = pd.read_csv("training_features.csv", header=None)
    test_df = pd.read_csv("testing_features.csv", header=None)
    validation_df = pd.read_csv("validation_features.csv", header=None)

    # Prepare training data
    X_train = train_df.iloc[:, :-1].values
    y_train = train_df.iloc[:, -1].values
    
    # Prepare testing data
    X_test = test_df.iloc[:, :-1].values
    y_test = test_df.iloc[:, -1].values

    # Prepare validation data
    X_val = validation_df.iloc[:, :-1].values
    y_val = validation_df.iloc[:, -1].values

    # Scale the features
    # IMPORTANT: Fit the scaler ONLY on the training data
    scaler = StandardScaler()
    X_train = scaler.fit_transform(X_train)
    # Transform test and validation data using the same scaler
    X_test = scaler.transform(X_test)
    X_val = scaler.transform(X_val)

    # Train the SVM model
    model = SVC(kernel='rbf', probability=True, random_state=42)
    print("Training SVM model on the training set...")
    model.fit(X_train, y_train)
    print("Training complete.")

    # Evaluate the model on the testing set
    y_pred_test = model.predict(X_test)
    test_accuracy = accuracy_score(y_test, y_pred_test)
    print(f"Model Accuracy on Test Set: {test_accuracy * 100:.2f}%")

    # Evaluate the model on the validation set
    y_pred_val = model.predict(X_val)
    val_accuracy = accuracy_score(y_val, y_pred_val)
    print(f"Model Accuracy on Validation Set: {val_accuracy * 100:.2f}%")

    # Save the final trained model and the scaler
    with open(MODEL_OUTPUT_PATH, 'wb') as f:
        pickle.dump(model, f)
    with open(SCALER_OUTPUT_PATH, 'wb') as f:
        pickle.dump(scaler, f)
        
    print(f"Model saved to {MODEL_OUTPUT_PATH}")
    print(f"Scaler saved to {SCALER_OUTPUT_PATH}")