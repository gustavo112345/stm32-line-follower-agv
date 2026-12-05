/**
 * @file    motor_models.h
 * @brief   
 * @date    05/12/2026
 */

#ifndef MOTOR_MODELS_H_
#define MOTOR_MODELS_H_

#define K_RIGHT 0.1033f
#define K_LEFT 0.1095f
#define V0_RIGHT 0.624f
#define V0_LEFT 0.805f

float feedforward(float w, float K, float V0);

#endif /* MOTOR_MODELS_H_ */
